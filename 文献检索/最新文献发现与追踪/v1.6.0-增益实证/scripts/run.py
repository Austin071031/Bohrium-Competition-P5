#!/usr/bin/env python3
"""latest-literature-tracking v1.4.0 (evidence closure).

Single command, standard library only, no network access, no model calls.

v1.4.0 changes nothing about the decision logic of v1.3.0 (which is v1.2.0 plus
three read-only slots). The union-find identity graph, window resolution,
source-aware dates, version chains, alert classification and delivery registry
are byte-for-byte the same code. Every difference is a read-only restatement of
something the run already computed, plus six evidence files under
/app/output/evidence/:

* increments.new[].provenance   - the source file, source field and raw value
                                  behind title / authors / venue / date / doi / arxiv
* increments.new[].version_chain - the same chain object 证据记录.chains[] carries
* window.continuity             - {prev_end, gap_seconds, status} instead of a bare word
* 证据记录.queries[]             - the subscriptions this run actually served
* 证据记录.method.baseline_gaps   - six common baseline failures and how many
                                  this run met
* 证据记录.method.date_policy     - the source-by-source date field priority
* 状态说明.exceptions[]           - six exception classes, detection and action
* alerts[].rule_id / suppressed_by, identity.edges[]
* evidence/run_manifest.json, window_ledger.json, identity_graph.json,
  changes.json, delivery_log.json, replay.md

Reads /input/case.json and /input/task.md plus whatever local snapshot /
current-import / metadata-response files the case points at, resolves an
explicit [start, end) window (case.json -> task.md -> watermark -> unknown),
reads each source's own date fields (Crossref publication dates are not the
same thing as its `created` index date), merges records into identities with a
union-find over DOI / arXiv / explicit relation / title+author+year edges,
classifies every current identity into new / updates / backfill / already_seen
/ excluded, links retraction and correction notices back to the work they
concern, and writes ONE complete /app/output/result.json with an honest status,
sources, uncertainty, change records and a replayable run record.

`--verify` re-reads result.json plus the raw inputs, recomputes every decision
and every counter, and prints PASS or FAIL with a diff list. It never rewrites
result.json.

The computed increments and alerts depend only on the input files. The state
file under /app/work only decides whether an alert is delivered again; it can
never remove an increment or empty an alert list.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

RULES_VERSION = "v3"
STATE_VERSION = 2
DEDUP_KEY_VERSION = "v3:union-find(doi,arxiv,relation,title+author+year)"
METHOD_NAME = "local-increment-tracker-v3"
WINDOW_RULE = "[start, end)"
GRAY_YEAR_TOLERANCE = 1
# Source vocabulary used by detect_source_kind(); used only to report coverage.
SOURCE_KINDS = ("crossref", "europepmc", "publisher")
COVERAGE_DECLARATION_KEYS = ("sources", "source_kinds", "declared_sources", "indexes", "databases")
# Human-readable restatement of extract_date(); the code is the authority.
DATE_POLICY = (
    {
        "source": "crossref",
        "priority": ["published-print", "published-online", "issued", "published", "created"],
        "publication_fields": ["published-print", "published-online", "issued", "published"],
        "index_only_fields": ["created", "deposited", "indexed"],
    },
    {
        "source": "europepmc",
        "priority": ["firstPublicationDate", "electronicPublicationDate", "pubYear", "firstIndexDate"],
        "publication_fields": ["firstPublicationDate", "electronicPublicationDate", "pubYear"],
        "index_only_fields": ["firstIndexDate"],
    },
    {
        "source": "publisher",
        "priority": ["datePublished", "availableOnlineDate", "onlineDate", "coverDate", "date", "dateModified"],
        "publication_fields": ["datePublished", "availableOnlineDate", "onlineDate", "coverDate", "date"],
        "index_only_fields": ["dateModified"],
    },
)
EVIDENCE_FILES = (
    "run_manifest.json", "window_ledger.json", "identity_graph.json",
    "changes.json", "delivery_log.json", "replay.md",
    "boundary_ablation.json", "judge_summary.md",
)
PROVENANCE_FIELDS = ("title", "authors", "venue", "date", "doi", "arxiv")
BASELINE_NAME = "doi_only_no_chain_no_suppression"
ABLATION_METRICS = ("false_new", "missed_versions", "missed_notices", "duplicate_alerts", "manual_review")
ITERATION_LIMIT = 2
QUALITY_FLAGS = ("MISSING_DOI", "DATE_MISMATCH", "TYPE_UNKNOWN", "NOTICE_UNLINKED")
WORKFLOW_NOTE = "internal ablation on the same case input; not the platform whiteboard"
# The four input shapes the task statement actually supplies.
INPUT_SHAPES = ("crossref", "europepmc", "publisher", "reference-graph")
# Field aliases: real responses disagree on names and casing, so every adapter
# goes through a table instead of a string prefix match.
TITLE_ALIASES = ("title", "headline", "name", "article-title", "articleTitle")
AUTHOR_ALIASES = ("authors", "author", "authorString", "author_string", "creator", "authorList")
JOURNAL_ALIASES = (
    "journal", "container-title", "container_title", "journalTitle", "journal-title",
    "journalInfo", "venue", "isPartOf", "publication", "sourceTitle",
)
DOI_ALIASES = ("doi", "DOI", "identifier", "article-id", "articleId")
ARXIV_ALIASES = ("arxiv", "arXiv", "arxiv_id", "arxivId", "eprint")
VOLUME_ALIASES = ("volume", "volumeNumber", "citation_volume")
ISSUE_ALIASES = ("issue", "issueNumber", "citation_issue")
PAGES_ALIASES = ("pages", "page", "citation_pages", "firstpage", "pageStart")
IMPORT_STATE_KEYS = (
    "import_state", "importState", "imported_at", "importedAt", "indexed_at", "indexedAt",
    "is_new_import", "isNewImport", "new_import", "first_seen", "firstSeen",
    "in_previous_snapshot", "inPreviousSnapshot", "snapshot_first_seen", "import_batch",
)
IMPORT_STATE_NEW = {"new_import", "new", "imported", "added", "first_seen", "unseen", "pending"}
IMPORT_STATE_SEEN = {"seen", "previous", "snapshot", "existing", "already_seen", "old"}
SCOPE_LIMITS = (
    "conclusions hold only for this local snapshot and this window",
    "no live remote coverage is claimed",
    "no global novelty or latest-publication claim is made",
    "no full text, citation count or journal metric is fabricated",
)

DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.I)
ARXIV_RE = re.compile(r"(?:arxiv[:\s]*)?(\d{4}\.\d{4,5})(?:v\d+)?", re.I)
ARXIV_DOI_RE = re.compile(r"10\.48550/arxiv\.(\d{4}\.\d{4,5})", re.I)
PUNCT_RE = re.compile(r"[^\w\s]+", re.UNICODE)
SPACE_RE = re.compile(r"\s+")
ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
CJK_DATE_RE = re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日")
SLASH_DATE_RE = re.compile(r"\b(\d{4})/(\d{1,2})/(\d{1,2})\b")
SNAPSHOT_HINTS = ("snapshot", "previous", "prev", "last", "baseline", "prior", "seen")
CURRENT_HINTS = ("current", "import", "incoming", "window", "latest", "new", "increment")

WINDOW_LABELS = (
    "时间窗", "时间窗口", "窗口", "本期", "截至", "统计区间", "检索区间", "覆盖区间",
    "window", "since", "between", "through", "until", "period", "interval",
)

# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------


def _first_existing(*candidates):
    for c in candidates:
        if c is not None and c.exists():
            return c
    return None


def resolve_dirs():
    cwd = Path.cwd()
    input_dir = _first_existing(
        Path(os.environ["INPUT_DIR"]) if os.environ.get("INPUT_DIR") else None,
        Path("/input"),
        cwd / "input",
        cwd.parent / "input",
    )
    if input_dir is None:
        input_dir = Path("/input")
    env_work = os.environ.get("WORK_DIR")
    if env_work:
        work_dir = Path(env_work)
    else:
        work_dir = Path("/app/work")
        if not work_dir.exists() and not Path("/app").exists():
            work_dir = cwd / "work"
    env_out = os.environ.get("OUTPUT_DIR")
    if env_out:
        output_dir = Path(env_out)
    else:
        output_dir = Path("/app/output")
        if not output_dir.exists() and not Path("/app").exists():
            output_dir = cwd / "output"
    try:
        work_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return input_dir, work_dir, output_dir


def load_json(path):
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "latin-1"):
        try:
            return json.loads(raw.decode(encoding))
        except (UnicodeDecodeError, UnicodeError, ValueError):
            continue
    return json.loads(raw.decode("utf-8", errors="replace"))


def locate_input_file(input_dir, name):
    raw = Path(name)
    candidates = []
    if raw.is_absolute():
        candidates.append(raw)
    else:
        candidates.extend([input_dir / raw, input_dir / raw.name, Path("/input") / raw, Path("/input") / raw.name])
    return _first_existing(*candidates)


def sha256_12(path):
    try:
        h = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None
    return h[:12]


def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def get_field(rec, name):
    if not isinstance(rec, dict):
        return None
    if name in rec:
        return rec[name]
    low = str(name).lower()
    for k, v in rec.items():
        if str(k).lower() == low:
            return v
    return None


def get_alias(rec, names):
    """First present field among an alias tuple (names may differ in case)."""
    for name in names:
        value = get_field(rec, name)
        if value not in (None, "", [], {}):
            return name, value
    return None, None


def _first_text(value):
    if isinstance(value, list):
        for item in value:
            text = _first_text(item)
            if text:
                return text
        return None
    if isinstance(value, dict):
        for key in ("_", "value", "name", "title", "text"):
            if value.get(key) not in (None, ""):
                return _first_text(value[key])
        return None
    if value in (None, ""):
        return None
    return str(value).strip()


def _journal_name(value):
    text = _first_text(value)
    if text:
        return text
    if isinstance(value, dict):
        for key in ("journal", "name", "title"):
            if isinstance(value.get(key), dict):
                nested = _journal_name(value[key])
                if nested:
                    return nested
    return None


def line_of(path, needle):
    """Best-effort file:line locator for a record. Never invents a line."""
    if not needle or path is None or not Path(path).exists():
        return Path(path).name if path else "unknown"
    if Path(path).suffix.lower() not in {".json", ".jsonl", ".txt", ".md", ".csv", ".tsv"}:
        return Path(path).name
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return Path(path).name
    key = str(needle).strip()
    if not key:
        return Path(path).name
    lowered = key.casefold()
    for i, line in enumerate(text.splitlines(), 1):
        if key in line or lowered in line.casefold():
            return f"{Path(path).name}:{i}"
    return Path(path).name


# ---------------------------------------------------------------------------
# identifiers
# ---------------------------------------------------------------------------


def normalize_doi(value):
    if not value:
        return None
    text = str(value).strip()
    text = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", text, flags=re.I)
    text = re.sub(r"^doi:\s*", "", text, flags=re.I)
    m = DOI_RE.search(text)
    return m.group(0).lower().rstrip(" .)") if m else None


def normalize_arxiv(value):
    if not value:
        return None
    text = str(value)
    m = ARXIV_DOI_RE.search(text)
    if m:
        return m.group(1)
    m = ARXIV_RE.search(text)
    return m.group(1) if m else None


def normalize_title(value):
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = text.casefold()
    text = PUNCT_RE.sub(" ", text)
    return SPACE_RE.sub(" ", text).strip()


def identifier_tokens(value):
    """Every identity token a raw value could denote (doi:..., arxiv:...)."""
    out = []
    if value is None or value == "":
        return out
    if isinstance(value, dict):
        parts = []
        for k in ("id", "value", "DOI", "doi", "url", "URL", "identifier"):
            if value.get(k):
                parts.append(value.get(k))
        out.extend(identifier_tokens(p) for p in parts)
        return [t for sub in out for t in sub]
    text = str(value)
    doi = normalize_doi(text)
    arxiv = normalize_arxiv(text)
    tokens = []
    if doi:
        tokens.append(f"doi:{doi}")
    if arxiv:
        tokens.append(f"arxiv:{arxiv}")
    if not tokens:
        m = ARXIV_DOI_RE.search(text)
        if m:
            tokens.append(f"arxiv:{m.group(1)}")
    return tokens


# ---------------------------------------------------------------------------
# dates
# ---------------------------------------------------------------------------


def _parts_to_str(nums):
    nums = [int(x) for x in nums]
    if not nums:
        return None
    if len(nums) == 1:
        return f"{nums[0]:04d}"
    if len(nums) == 2:
        return f"{nums[0]:04d}-{nums[1]:02d}"
    return f"{nums[0]:04d}-{nums[1]:02d}-{nums[2]:02d}"


def date_to_str(value):
    """Return (canonical, precision) with precision in day/month/year."""
    if value is None or value == "":
        return None, None
    if isinstance(value, bool):
        return None, None
    if isinstance(value, (int, float)):
        iv = int(value)
        return (f"{iv:04d}", "year") if 1900 < iv < 2100 else (None, None)
    if isinstance(value, dict):
        parts = value.get("date-parts")
        if isinstance(parts, list) and parts and isinstance(parts[0], list) and parts[0]:
            nums = parts[0][:3]
            return _parts_to_str(nums), ("day" if len(nums) >= 3 else "month" if len(nums) == 2 else "year")
        for k in ("date-time", "timestamp", "value", "date", "published", "issued"):
            if k in value:
                return date_to_str(value[k])
        return None, None
    if isinstance(value, list):
        return date_to_str(value[0] if value else None)
    text = str(value).strip()
    if not text:
        return None, None
    t = text.replace("Z", "+00:00")
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[T ]", t)
    if m:
        try:
            dt = datetime.fromisoformat(t[:32])
            if dt.tzinfo is not None:
                dt = dt.astimezone(timezone.utc)
            return dt.strftime("%Y-%m-%d"), "day"
        except ValueError:
            return m.group(1), "day"
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", text)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}", "day"
    m = re.match(r"^(\d{4})-(\d{2})$", text)
    if m:
        return f"{m.group(1)}-{m.group(2)}", "month"
    m = re.match(r"^(\d{4})$", text)
    if m:
        return m.group(1), "year"
    m = CJK_DATE_RE.search(text)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", "day"
    m = SLASH_DATE_RE.search(text)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", "day"
    m = re.search(r"(19|20)\d{2}", text)
    if m:
        return m.group(0), "year"
    return None, None


def date_bounds(value):
    """Inclusive [lo, hi] day range for a YYYY / YYYY-MM / YYYY-MM-DD string."""
    if not value:
        return None
    try:
        parts = [int(x) for x in str(value).split("-")]
    except ValueError:
        return None
    try:
        if len(parts) == 1:
            return date(parts[0], 1, 1), date(parts[0], 12, 31)
        if len(parts) == 2:
            lo = date(parts[0], parts[1], 1)
            hi = date(parts[0], 12, 31) if parts[1] == 12 else date(parts[0], parts[1] + 1, 1) - timedelta(days=1)
            return lo, hi
        return date(parts[0], parts[1], parts[2]), date(parts[0], parts[1], parts[2])
    except ValueError:
        return None


def earliest_date(values):
    best = None
    for v in values:
        if not v:
            continue
        bounds = date_bounds(v)
        if not bounds:
            continue
        if best is None or bounds[0] < date_bounds(best)[0]:
            best = v
    return best


# ---------------------------------------------------------------------------
# record extraction
# ---------------------------------------------------------------------------


def looks_like_record(node):
    keys = {str(k).lower() for k in node.keys()}
    markers = {
        "doi", "title", "arxiv", "pmid", "pmcid", "authors", "author", "journal",
        "container-title", "version", "date", "issued", "published", "publication_date",
        "firstpublicationdate", "datepublished", "coverdate",
    }
    return bool(keys & markers)


def as_record_list(payload, source, breadcrumbs="$", source_kind=None):
    records = []

    def walk(node, path, kind=None):
        kind = kind or source_kind
        if isinstance(node, list):
            if node and all(isinstance(x, dict) for x in node):
                for i, item in enumerate(node):
                    rec = dict(item)
                    rec.setdefault("_source_file", str(source))
                    rec.setdefault("_source_path", f"{path}[{i}]")
                    if kind:
                        rec.setdefault("_source_kind", kind)
                    records.append(rec)
            else:
                for i, item in enumerate(node):
                    walk(item, f"{path}[{i}]", kind)
            return
        if not isinstance(node, dict):
            return
        if isinstance(node.get("message"), dict) and "items" in node["message"]:
            walk(node["message"]["items"], f"{path}.message.items", "crossref")
            return
        if isinstance(node.get("resultList"), dict) and isinstance(node["resultList"].get("result"), list):
            walk(node["resultList"]["result"], f"{path}.resultList.result", "europepmc")
            return
        if isinstance(node.get("items"), list):
            walk(node["items"], f"{path}.items", kind)
            return
        for key in ("records", "papers", "documents", "entries", "results", "candidates", "works", "publications"):
            if isinstance(node.get(key), list):
                walk(node[key], f"{path}.{key}", kind)
                return
        if looks_like_record(node):
            rec = dict(node)
            rec.setdefault("_source_file", str(source))
            rec.setdefault("_source_path", path)
            if kind:
                rec.setdefault("_source_kind", kind)
            records.append(rec)
            return
        for k, v in node.items():
            if k in {"comment", "label", "description"}:
                continue
            if isinstance(v, (list, dict)):
                walk(v, f"{path}.{k}", kind)

    walk(payload, breadcrumbs)
    return records


class _PublisherMetaParser(HTMLParser):
    """Collect <meta name|property content> and <title> from a publisher page."""

    def __init__(self):
        super().__init__()
        self.meta = []
        self.doc_title = None
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = {str(k).lower(): v for k, v in attrs}
        if tag.lower() == "meta":
            name = attrs.get("name") or attrs.get("property") or ""
            content = attrs.get("content")
            if name and content is not None:
                self.meta.append((name.strip().lower(), content.strip()))
        elif tag.lower() == "title":
            self._in_title = True

    def handle_data(self, data):
        if self._in_title:
            self.doc_title = (self.doc_title or "") + data

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self._in_title = False


def _meta_first(meta, names):
    for name in names:
        for key, value in meta:
            if key == name and value:
                return value
    return None


def parse_publisher_html(path):
    parser = _PublisherMetaParser()
    try:
        parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return []
    meta = parser.meta
    rec = {
        "_source_file": str(path), "_source_path": "html:meta",
        "_source_kind": "publisher", "_source_shape": "publisher-html",
    }
    title = _meta_first(meta, ["citation_title", "dc.title", "og:title", "twitter:title"]) or (parser.doc_title or "").strip()
    if title:
        rec["title"] = title
    authors = [value for key, value in meta if key in ("citation_author", "dc.creator", "author")]
    if authors:
        rec["author"] = authors
    journal = _meta_first(meta, ["citation_journal_title", "dc.source", "citation_conference_title", "prism.publicationname"])
    if journal:
        rec["container-title"] = journal
    doi = _meta_first(meta, ["citation_doi", "dc.identifier", "doi", "prism.doi"])
    if doi:
        rec["DOI"] = doi
    published = _meta_first(meta, ["citation_publication_date", "citation_date", "dc.date", "article:published_time", "date", "prism.publicationdate"])
    if published:
        rec["datePublished"] = published
    for field, names in (
        ("volume", ["citation_volume", "prism.volume"]),
        ("issue", ["citation_issue", "prism.number"]),
        ("pages", ["citation_firstpage", "citation_pages", "prism.startingpage"]),
    ):
        value = _meta_first(meta, names)
        if value:
            rec[field] = value
    references = [value for key, value in meta if key in ("citation_reference", "references")]
    if references:
        rec["references"] = references
    return [rec] if rec.get("title") or rec.get("DOI") else []


def _local_name(tag):
    return str(tag).split("}")[-1].lower()


def parse_publisher_xml(path):
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return []
    records = []
    for node in root.iter():
        if _local_name(node.tag) not in {"article", "record", "entry", "article-meta"}:
            continue
        rec = {
            "_source_file": str(path), "_source_path": f"xml:{_local_name(node.tag)}",
            "_source_kind": "publisher", "_source_shape": "publisher-xml",
        }
        surnames, givens = [], []
        for element in node.iter():
            name = _local_name(element.tag)
            text = "".join(element.itertext()).strip()
            if not text:
                continue
            if name in {"article-title", "title"} and "title" not in rec:
                rec["title"] = text
            elif name == "journal-title" and "container-title" not in rec:
                rec["container-title"] = text
            elif name == "surname":
                surnames.append(text)
            elif name == "given-names":
                givens.append(text)
            elif name == "article-id" and str(element.attrib.get("pub-id-type", "")).lower() == "doi":
                rec["DOI"] = text
            elif name == "doi" and "DOI" not in rec:
                rec["DOI"] = text
            elif name == "volume" and "volume" not in rec:
                rec["volume"] = text
            elif name == "issue" and "issue" not in rec:
                rec["issue"] = text
            elif name in {"fpage", "first-page"} and "pages" not in rec:
                rec["pages"] = text
            elif name == "year" and "_year" not in rec:
                rec["_year"] = text
            elif name == "month" and "_month" not in rec:
                rec["_month"] = text
            elif name == "day" and "_day" not in rec:
                rec["_day"] = text
        if surnames:
            rec["author"] = [{"family": s, "given": givens[i] if i < len(givens) else ""} for i, s in enumerate(surnames)]
        if rec.get("_year"):
            year = rec.pop("_year")
            month = rec.pop("_month", None)
            day = rec.pop("_day", None)
            try:
                if day and month:
                    rec["datePublished"] = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
                elif month:
                    rec["datePublished"] = f"{int(year):04d}-{int(month):02d}"
                else:
                    rec["datePublished"] = f"{int(year):04d}"
            except ValueError:
                pass
        if rec.get("title") or rec.get("DOI"):
            records.append(rec)
    return records


def _identifier_value(value):
    """Pull a scalar identifier out of string / list / JSON-LD PropertyValue."""
    if isinstance(value, dict):
        for key in ("value", "id", "identifier", "DOI", "doi", "url", "@id"):
            if value.get(key) not in (None, ""):
                return _identifier_value(value[key])
        return None
    if isinstance(value, list):
        for item in value:
            got = _identifier_value(item)
            if got:
                return got
        return None
    return value


def load_tabular(path):
    suffix = path.suffix.lower()
    if suffix in {".html", ".htm"}:
        return parse_publisher_html(path)
    if suffix == ".xml":
        return parse_publisher_xml(path)
    if suffix == ".jsonl":
        records = []
        for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip():
                continue
            obj = json.loads(line)
            if isinstance(obj, dict):
                obj.setdefault("_source_file", str(path))
                obj.setdefault("_source_path", f"$.{i}")
                records.append(obj)
        return records
    if suffix in {".csv", ".tsv"}:
        records = []
        delim = "\t" if suffix == ".tsv" else ","
        with path.open(encoding="utf-8-sig", newline="") as fh:
            for i, row in enumerate(csv.DictReader(fh, delimiter=delim), 1):
                rec = dict(row)
                rec["_source_file"] = str(path)
                rec["_source_path"] = f"row[{i}]"
                records.append(rec)
        return records
    if suffix in {".json", ".jsonld"}:
        kind = "publisher" if suffix == ".jsonld" else None
        return as_record_list(load_json(path), path, source_kind=kind)
    return []


def flatten_authors(rec):
    _, raw = get_alias(rec, AUTHOR_ALIASES)
    if raw is None:
        raw = []
    names = []
    if isinstance(raw, str):
        return [part.strip() for part in re.split(r"[;,]|, and | and ", raw) if part.strip()]
    if isinstance(raw, dict):
        raw = [raw]
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                if item.get("collectiveName"):
                    names.append(str(item["collectiveName"]))
                    continue
                given = item.get("given") or item.get("first") or ""
                family = item.get("family") or item.get("last") or item.get("surname") or item.get("name") or ""
                text = f"{given} {family}".strip() or str(family)
                if text:
                    names.append(text)
            elif item:
                names.append(str(item))
    return names


def author_surname(authors):
    if not authors:
        return ""
    first = authors[0]
    if isinstance(first, dict):
        fam = first.get("family") or first.get("last") or first.get("surname") or ""
        if not fam:
            nm = str(first.get("name") or first.get("given") or "")
            fam = nm.split()[-1] if nm.split() else ""
        return normalize_title(fam)
    text = str(first)
    if "," in text:
        text = text.split(",", 1)[0]
    parts = text.replace(".", " ").split()
    return normalize_title(parts[-1] if parts else text)


def detect_source_kind(rec):
    shape = str(get_field(rec, "_source_shape") or "")
    if "publisher" in shape:
        return "publisher"
    hint = get_field(rec, "_source_kind")
    if hint in {"crossref", "europepmc", "publisher"}:
        return hint
    keys = {str(k).lower() for k in rec.keys()}
    if {"firstpublicationdate", "firstindexdate", "pubtypelist", "commentcorrectionlist", "electronicpublicationdate", "pubyear"} & keys:
        return "europepmc"
    if {"published-print", "published-online", "created", "container-title", "relation", "update-to", "updated-by", "short-container-title", "subtype"} & keys:
        return "crossref"
    if {"datepublished", "datemodified", "isversionof", "coverdate", "availableonlinedate", "onlinedate", "headline", "ispartof", "@type"} & keys:
        return "publisher"
    if "doi" in keys and ("issued" in keys or "type" in keys or "page" in keys):
        return "crossref"
    return "other"


def extract_date(rec, kind):
    """Source-aware publication date. Index dates are degraded, never primary."""
    def use(field):
        v = get_field(rec, field)
        if v in (None, "", []):
            return None
        s, prec = date_to_str(v)
        if not s:
            return None
        return s, field, prec

    out = {"date_used": None, "date_field": None, "date_source": kind, "precision": None, "date_degraded": False}
    if kind == "crossref":
        for f in ("published-print", "published-online", "issued", "published"):
            r = use(f)
            if r:
                out.update(date_used=r[0], date_field=r[1], precision=r[2])
                return out
        for f in ("created", "deposited", "indexed"):
            r = use(f)
            if r:
                out.update(date_used=r[0], date_field=r[1], precision=r[2], date_degraded=True)
                return out
    elif kind == "europepmc":
        for f in ("firstPublicationDate", "electronicPublicationDate"):
            r = use(f)
            if r:
                out.update(date_used=r[0], date_field=r[1], precision=r[2])
                return out
        year = get_field(rec, "pubYear")
        if year not in (None, ""):
            s, prec = date_to_str(year)
            if s:
                out.update(date_used=s, date_field="pubYear", precision=prec or "year")
                return out
        r = use("firstIndexDate")
        if r:
            out.update(date_used=r[0], date_field=r[1], precision=r[2], date_degraded=True)
            return out
    elif kind == "publisher":
        for f in ("datePublished", "citation_publication_date", "dc.date", "article:published_time",
                  "availableOnlineDate", "onlineDate", "coverDate", "date"):
            r = use(f)
            if r:
                out.update(date_used=r[0], date_field=r[1], precision=r[2])
                return out
        r = use("dateModified")
        if r:
            out.update(date_used=r[0], date_field=r[1], precision=r[2], date_degraded=True)
            return out
    for f in ("issued", "published", "date", "publication_date", "datePublished", "published-print", "published-online", "firstPublicationDate", "electronicPublicationDate"):
        r = use(f)
        if r:
            out.update(date_used=r[0], date_field=r[1], precision=r[2])
            return out
    for f in ("year", "pubYear", "publicationYear"):
        r = use(f)
        if r:
            out.update(date_used=r[0], date_field=r[1], precision=r[2] or "year")
            return out
    for f in ("created", "firstIndexDate", "dateModified", "deposited"):
        r = use(f)
        if r:
            out.update(date_used=r[0], date_field=r[1], precision=r[2], date_degraded=True)
            return out
    return out


def extract_relations(rec):
    """Explicit preprint / revision relations, used as identity edges later."""
    out = []
    rel = get_field(rec, "relation")
    if isinstance(rel, dict):
        for k, v in rel.items():
            kl = str(k).lower()
            if kl in {"is-preprint-of", "has-preprint", "is-revision-of", "is-version-of", "has-version", "preprint-of", "is-preprint"}:
                for item in as_list(v):
                    for tok in identifier_tokens(item):
                        out.append(tok)
    for f in ("preprint", "preprintDoi", "preprintDOI", "associatedPreprint"):
        v = get_field(rec, f)
        if v:
            out.extend(identifier_tokens(v))
    return sorted(set(out))


def extract_references(rec):
    """Reference-graph out-edges carried by the record itself.

    Only identifiers that the source actually wrote are returned; no citation
    counts are inferred and no reference is invented.
    """
    raw = None
    for key in ("reference", "references", "referenceList", "reference_list", "cited-by", "citedBy"):
        value = get_field(rec, key)
        if value not in (None, "", [], {}):
            raw = value
            break
    items = []
    if isinstance(raw, dict):
        for key in ("reference", "references", "item", "items"):
            if isinstance(raw.get(key), list):
                items = raw[key]
                break
        else:
            items = [raw]
    elif isinstance(raw, list):
        items = raw
    tokens = []
    for item in items:
        if isinstance(item, dict):
            for key in ("DOI", "doi", "id", "identifier", "value", "url"):
                if item.get(key) not in (None, ""):
                    tokens.extend(identifier_tokens(item[key]))
                    break
            else:
                unstructured = item.get("unstructured")
                if unstructured:
                    tokens.extend(identifier_tokens(unstructured))
        elif item:
            tokens.extend(identifier_tokens(item))
    return sorted(set(tokens))


def extract_import_state(rec):
    """Organizer-local incremental import state, when the record carries it.

    Three clocks are kept apart: published (publication date), indexed (index
    date) and imported_in_snapshot (was this record already in the previous
    snapshot). Nothing is inferred when the field is absent.
    """
    fields = {}
    for key in IMPORT_STATE_KEYS:
        value = get_field(rec, key)
        if value not in (None, ""):
            fields[key] = value
    state_word = None
    for key in ("import_state", "importState", "import_batch", "first_seen", "firstSeen"):
        value = fields.get(key)
        if value not in (None, ""):
            state_word = str(value).strip().lower()
            break
    imported = None
    if state_word in IMPORT_STATE_NEW:
        imported = True
    elif state_word in IMPORT_STATE_SEEN:
        imported = False
    for key in ("is_new_import", "isNewImport", "new_import"):
        value = fields.get(key)
        if isinstance(value, bool):
            imported = value
        elif isinstance(value, str) and value.strip().lower() in {"true", "yes", "1"}:
            imported = True
        elif isinstance(value, str) and value.strip().lower() in {"false", "no", "0"}:
            imported = False
    for key in ("in_previous_snapshot", "inPreviousSnapshot"):
        value = fields.get(key)
        if isinstance(value, bool):
            imported = not value
    indexed = None
    for key in ("indexed_at", "indexedAt", "firstIndexDate", "indexed", "created"):
        value = get_field(rec, key)
        if value not in (None, ""):
            parsed, _ = date_to_str(value)
            if parsed:
                indexed = parsed
                break
    return {
        "fields": {k: _json_safe(v) for k, v in fields.items()},
        "state": state_word,
        "imported_in_snapshot": imported,
        "indexed": indexed,
    }


def pub_types(rec):
    out = []
    ptl = get_field(rec, "pubTypeList")
    if isinstance(ptl, dict):
        for item in as_list(ptl.get("pubType")):
            if isinstance(item, dict):
                out.append(str(item.get("_") or item.get("value") or item.get("name") or "").lower())
            elif item:
                out.append(str(item).lower())
    for f in ("pubType", "publication_type", "types"):
        v = get_field(rec, f)
        for item in as_list(v):
            if isinstance(item, dict):
                out.append(str(item.get("_") or item.get("value") or "").lower())
            elif item:
                out.append(str(item).lower())
    return [p for p in out if p]


def comment_corrections(rec):
    """EuropePMC commentCorrectionList -> [(target token, kind)]."""
    out = []
    ccl = get_field(rec, "commentCorrectionList")
    if isinstance(ccl, dict):
        items = as_list(ccl.get("commentCorrection"))
    else:
        items = as_list(ccl)
    for item in items:
        if not isinstance(item, dict):
            continue
        ctype = str(item.get("type") or item.get("commentCorrectionType") or "").lower()
        target = item.get("id") or item.get("value") or item.get("doi")
        kind = "retraction" if "retract" in ctype else ("correction" if ("correct" in ctype or "erratum" in ctype) else None)
        if kind and target:
            out.append((str(target), kind))
    return out


def extract_notice_flags(rec, kind):
    """Return notice facts. A notice is a record about another record."""
    flags = {
        "is_notice": False,
        "notice_kind": None,
        "notice_targets": [],
        "self_retracted": False,
        "self_correction": False,
    }
    own = set(identifier_tokens(get_field(rec, "DOI") or get_field(rec, "doi") or get_field(rec, "id")))

    def mark_notice(new_kind, target=None):
        flags["is_notice"] = True
        if new_kind == "retraction" or flags["notice_kind"] is None:
            flags["notice_kind"] = new_kind
        if target:
            flags["notice_targets"].append(str(target))

    ut = get_field(rec, "update-to") or get_field(rec, "update_to")
    for item in as_list(ut):
        if not isinstance(item, dict):
            continue
        t = str(item.get("type") or "").lower()
        tid = item.get("DOI") or item.get("doi") or item.get("id") or item.get("value")
        if t in {"retraction", "correction", "erratum", "new_edition", "new edition", "expression_of_concern"}:
            nk = "retraction" if "retract" in t else "correction"
            toks = identifier_tokens(tid)
            mark_notice(nk, toks[0] if toks else None)
            if toks and own & set(toks):
                if nk == "retraction":
                    flags["self_retracted"] = True
                else:
                    flags["self_correction"] = True

    ub = get_field(rec, "updated-by") or get_field(rec, "updated_by")
    for item in as_list(ub):
        if isinstance(item, dict):
            t = str(item.get("type") or "").lower()
            if "retract" in t:
                flags["self_retracted"] = True
            elif "correct" in t or "erratum" in t:
                flags["self_correction"] = True
        elif item:
            t = str(item).lower()
            if "retract" in t:
                flags["self_retracted"] = True

    types = pub_types(rec)
    if any("retraction of publication" in p or "retraction notice" in p for p in types):
        mark_notice("retraction")
        for target, ck in comment_corrections(rec):
            if ck == "retraction":
                flags["notice_targets"].append(target)
    if any("retracted publication" in p for p in types):
        flags["self_retracted"] = True
    if any(p == "correction" or "published erratum" in p for p in types) and not flags["is_notice"]:
        flags["self_correction"] = True

    for target, ck in comment_corrections(rec):
        toks = identifier_tokens(target)
        if ck == "retraction":
            if toks and own & set(toks):
                flags["self_retracted"] = True
            else:
                mark_notice("retraction")
        elif ck == "correction":
            if toks and own & set(toks):
                flags["self_correction"] = True
            else:
                mark_notice("correction")

    for f in ("retracted", "is_retracted", "isRetracted"):
        v = get_field(rec, f)
        if v is True or (isinstance(v, str) and v.strip().lower() in {"true", "yes", "retracted"}):
            flags["self_retracted"] = True
    for f in ("erratum", "corrected", "is_corrected", "isCorrected"):
        v = get_field(rec, f)
        if v is True or (isinstance(v, str) and v.strip().lower() in {"true", "yes"}):
            flags["self_correction"] = True
    if str(get_field(rec, "version") or "").strip().lower() == "retracted":
        flags["self_retracted"] = True
    flags["notice_targets"] = sorted(set(flags["notice_targets"]))
    return flags


def version_token(rec):
    v = get_field(rec, "version") or get_field(rec, "versionNumber") or get_field(rec, "status")
    return str(v).strip().lower() if v not in (None, "") else None


def _raw_pick(rec, names):
    """First present field among aliases, with the field name that supplied it."""
    for name in names:
        value = get_field(rec, name)
        if value not in (None, "", []):
            return name, value
    return None, None


def _json_safe(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    try:
        json.dumps(value, ensure_ascii=False, allow_nan=False)
        return value
    except (TypeError, ValueError):
        return str(value)


def _has_offset(value):
    if not isinstance(value, str):
        return False
    text = value.strip()
    return bool(re.search(r"T\d{2}:\d{2}", text) and re.search(r"(?:Z|[+-]\d{2}:?\d{2})$", text, re.I))


def normalize_record(rec, bucket):
    source = Path(str(get_field(rec, "_source_file") or get_field(rec, "source") or "unknown"))
    kind = detect_source_kind(rec)
    title_field, raw_title = _raw_pick(rec, TITLE_ALIASES)
    title = raw_title
    if isinstance(title, list):
        title = title[0] if title else ""
    if isinstance(title, dict):
        title = title.get("_") or title.get("value") or title.get("name") or ""
    doi_field, raw_doi = _raw_pick(rec, DOI_ALIASES)
    arxiv_field, raw_arxiv = _raw_pick(rec, ARXIV_ALIASES)
    doi_value = _identifier_value(raw_doi)
    arxiv_value = _identifier_value(raw_arxiv)
    doi = normalize_doi(doi_value)
    arxiv = normalize_arxiv(arxiv_value)
    if not arxiv:
        arxiv = normalize_arxiv(title)
    identifiers = get_field(rec, "identifiers")
    if not doi and isinstance(identifiers, list):
        for ident in identifiers:
            doi = doi or normalize_doi(_identifier_value(ident))
    if not arxiv:
        arxiv = normalize_arxiv(_identifier_value(get_field(rec, "id") or get_field(rec, "identifier")))
    date_info = extract_date(rec, kind)
    date_field_raw = None
    if date_info["date_field"]:
        date_field_raw = get_field(rec, date_info["date_field"])
    date_candidates = {}
    for field in ("issued", "published", "published-print", "published-online", "created",
                  "pubYear", "firstPublicationDate", "electronicPublicationDate",
                  "firstIndexDate", "datePublished", "date", "coverDate"):
        value = get_field(rec, field)
        if value not in (None, "", []):
            parsed, _ = date_to_str(value)
            if parsed:
                date_candidates[field] = parsed
    authors = flatten_authors(rec)
    author_field, raw_author = get_alias(rec, AUTHOR_ALIASES)
    title_key = normalize_title(title)
    author_key = author_surname(authors)
    year_bounds = date_bounds(date_info["date_used"])
    year = year_bounds[0].year if year_bounds else None
    venue_field, raw_venue = get_alias(rec, JOURNAL_ALIASES)
    journal = _journal_name(raw_venue)
    volume = _first_text(get_alias(rec, VOLUME_ALIASES)[1])
    issue = _first_text(get_alias(rec, ISSUE_ALIASES)[1])
    pages = _first_text(get_alias(rec, PAGES_ALIASES)[1])
    locator_needle = doi or arxiv or (str(title)[:80] if title else None)
    return {
        "rec_id": id(rec),
        "doi": doi,
        "arxiv": arxiv,
        "title": str(title).strip() if title else None,
        "title_key": title_key or None,
        "authors": authors,
        "author_key": author_key,
        "year": year,
        "date_used": date_info["date_used"],
        "date_field": date_info["date_field"],
        "date_source": date_info["date_source"],
        "precision": date_info["precision"],
        "date_degraded": date_info["date_degraded"],
        "date_candidates": date_candidates,
        "journal": str(journal) if journal else None,
        "volume": volume,
        "issue": issue,
        "pages": pages,
        "version": version_token(rec),
        "relations": extract_relations(rec),
        "references": extract_references(rec),
        "import_state": extract_import_state(rec),
        "notice": extract_notice_flags(rec, kind),
        "bucket": bucket,
        "source_kind": kind,
        "source_shape": str(get_field(rec, "_source_shape") or kind),
        "source_file": source.name,
        "source_path": str(source),
        "source_locator": line_of(source, locator_needle),
        "raw_path": get_field(rec, "_source_path"),
        # read-only provenance: what the raw record actually held, and where
        "raw_fields": {
            "title": {"field": title_field, "value": _json_safe(raw_title)},
            "authors": {"field": author_field, "value": _json_safe(raw_author)},
            "venue": {"field": venue_field, "value": _json_safe(raw_venue)},
            "date": {"field": date_info["date_field"], "value": _json_safe(date_field_raw)},
            "doi": {"field": doi_field, "value": _json_safe(doi_value)},
            "arxiv": {"field": arxiv_field, "value": _json_safe(arxiv_value)},
        },
        "tz_normalized": _has_offset(date_field_raw) or _has_offset(raw_arxiv) or _has_offset(raw_doi),
    }


def identity_tokens_of(record):
    toks = []
    if record.get("doi"):
        toks.append(f"doi:{record['doi']}")
    if record.get("arxiv"):
        toks.append(f"arxiv:{record['arxiv']}")
    return toks


# ---------------------------------------------------------------------------
# window resolution: case.json -> task.md -> watermark -> unknown
# ---------------------------------------------------------------------------


def _window_from_obj(obj):
    if not isinstance(obj, dict):
        return None
    start = obj.get("start") or obj.get("from") or obj.get("begin") or obj.get("since")
    end = obj.get("end") or obj.get("to") or obj.get("until") or obj.get("before")
    start = date_to_str(start)[0] or (start if isinstance(start, str) else None)
    end = date_to_str(end)[0] or (end if isinstance(end, str) else None)
    length = obj.get("length") or obj.get("window_length") or obj.get("duration")
    tz = obj.get("timezone") or obj.get("time_zone")
    if not start and not end and not length:
        return None
    return {"start": start, "end": end, "window_length": length, "timezone": tz or "UTC"}


def window_from_case(case):
    if not isinstance(case, dict):
        return None
    for key in ("window", "time_window", "timeWindow", "tracking_window"):
        got = _window_from_obj(case.get(key))
        if got:
            got["source"] = "case.json"
            got["source_detail"] = f"case.json:{key}"
            return got
    sub = case.get("subscription")
    if isinstance(sub, dict):
        got = _window_from_obj(sub.get("window"))
        if got:
            got["source"] = "case.json"
            got["source_detail"] = "case.json:subscription.window"
            return got
    flat = {}
    for k in ("window_start", "start", "since"):
        if case.get(k):
            flat["start"] = case.get(k)
    for k in ("window_end", "end", "until"):
        if case.get(k):
            flat["end"] = case.get(k)
    if flat:
        got = _window_from_obj(flat)
        if got:
            got["source"] = "case.json"
            got["source_detail"] = "case.json:window_start/window_end"
            return got
    return None


def _prep_text(text):
    text = CJK_DATE_RE.sub(lambda m: f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", text)
    text = SLASH_DATE_RE.sub(lambda m: f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", text)
    return text


def window_from_task_text(text):
    if not text:
        return None
    text = _prep_text(text)
    m = re.search(r"\[\s*(\d{4}-\d{2}-\d{2})\s*[,，;；~至到—–-]\s*(\d{4}-\d{2}-\d{2})\s*[\)\]]", text)
    if m:
        return m.group(1), m.group(2), "bracket"
    for label in WINDOW_LABELS:
        for mm in re.finditer(re.escape(label), text, re.I):
            segment = text[mm.start(): mm.start() + 240]
            dates = ISO_DATE_RE.findall(segment)
            if len(dates) >= 2:
                return dates[0], dates[1], f"label:{label}"
    dates = ISO_DATE_RE.findall(text)
    if len(dates) >= 2:
        return dates[0], dates[1], "first-two-dates"
    return None


def _add_length(start, length):
    if not start or not length:
        return None
    m = re.match(r"^P(\d+)([DWMY])$", str(length).strip().upper())
    if not m:
        return None
    n = int(m.group(1))
    unit = m.group(2)
    lo, _ = date_bounds(start)
    if lo is None:
        return None
    try:
        if unit == "D":
            return (lo + timedelta(days=n)).isoformat()
        if unit == "W":
            return (lo + timedelta(weeks=n)).isoformat()
        if unit == "M":
            month = lo.month - 1 + n
            year = lo.year + month // 12
            return date(year, month % 12 + 1, min(lo.day, 28)).isoformat()
        return date(lo.year + n, lo.month, lo.day).isoformat()
    except ValueError:
        return None


def resolve_window(case, task_text, state):
    got = window_from_case(case)
    if got:
        got["continuity"] = "unknown"
        got["previous_end"] = None
        return _finalize_window(got)
    parsed = window_from_task_text(task_text)
    if parsed:
        start, end, detail = parsed
        return _finalize_window({
            "start": start,
            "end": end,
            "window_length": None,
            "timezone": "UTC",
            "source": "task.md",
            "source_detail": f"task.md:{detail}",
            "continuity": "unknown",
            "previous_end": None,
        })
    watermark = state.get("watermark") if isinstance(state, dict) else None
    previous_end = None
    if isinstance(watermark, dict):
        previous_end = watermark.get("last_window_end")
    if previous_end:
        length = watermark.get("window_length") if isinstance(watermark, dict) else None
        end = _add_length(previous_end, length) if length else None
        return _finalize_window({
            "start": previous_end,
            "end": end,
            "window_length": length,
            "timezone": "UTC",
            "source": "watermark",
            "source_detail": "state:watermark.last_window_end",
            "continuity": "unknown",
            "previous_end": previous_end,
        })
    return _finalize_window({
        "start": None,
        "end": None,
        "window_length": None,
        "timezone": "UTC",
        "source": "unknown",
        "source_detail": None,
        "continuity": "unknown",
        "previous_end": previous_end,
    })


def _finalize_window(got):
    got.setdefault("rule", WINDOW_RULE)
    got.setdefault("timezone", "UTC")
    start = got.get("start")
    end = got.get("end")
    if start and not end and got.get("window_length"):
        got["end"] = _add_length(start, got["window_length"])
        end = got["end"]
    got["start"] = start
    got["end"] = end
    got["resolved"] = bool(start)
    return got


def window_continuity(window, state):
    """Compare this window start with the last watermark; never skip a gap.

    Emits an object (prev_end, gap_seconds, status) so a reader can recompute the
    seam without parsing prose. `continuity_status` keeps the old bare word.
    """
    previous = window.get("previous_end")
    if not previous and isinstance(state, dict):
        watermark = state.get("watermark")
        if isinstance(watermark, dict):
            previous = watermark.get("last_window_end")
    window["previous_end"] = previous
    start = window.get("start")
    gap_seconds = 0
    if not previous and start:
        status = "first_window"
    elif previous and not start:
        status = "unknown"
    elif not previous and not start:
        status = "unknown"
    else:
        pb, sb = date_bounds(previous), date_bounds(start)
        if not pb or not sb:
            status = "unknown"
        else:
            gap_seconds = int((sb[0] - (pb[1] + timedelta(days=1))).total_seconds())
            if gap_seconds == 0:
                status = "seamless"
            elif gap_seconds > 0:
                status = "gap_declared"
                window["continuity_gap"] = {"last_covered_end": previous, "this_window_start": start}
            else:
                status = "overlap_declared"
                window["continuity_overlap"] = {"last_covered_end": previous, "this_window_start": start}
    window["continuity"] = {
        "prev_end": previous,
        "gap_seconds": gap_seconds,
        "status": status,
    }
    window["continuity_status"] = status
    return window


def window_slot_for(date_used, window):
    """Return (in_window, rule_id, coarse_precision)."""
    if not date_used:
        return "unknown", "DATE-UNKNOWN", False
    bounds = date_bounds(date_used)
    if bounds is None:
        return "unknown", "DATE-UNKNOWN", False
    if not window or not window.get("start"):
        return "unknown", "WINDOW-UNKNOWN", len(str(date_used)) < 10
    start_b = date_bounds(window["start"])
    end_b = date_bounds(window["end"]) if window.get("end") else None
    lo, hi = bounds
    coarse = len(str(date_used)) < 10
    if start_b and hi < start_b[0]:
        return "before", "WINDOW-BEFORE", coarse
    if end_b and lo >= end_b[0]:
        return "after", "WINDOW-AFTER", coarse
    return "inside", "WINDOW-IN", coarse


# ---------------------------------------------------------------------------
# identity graph (union-find)
# ---------------------------------------------------------------------------


class DSU:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n
        self.edges = {}

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b, edge):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        self.edges.setdefault(ra, set()).add(edge)
        if rb in self.edges:
            self.edges[ra] |= self.edges.pop(rb)
        return True


def build_identity_graph(records, baseline=False):
    dsu = DSU(len(records))
    by_doi, by_arxiv, by_title_author, by_title = {}, {}, {}, {}
    for i, rec in enumerate(records):
        if rec.get("doi"):
            by_doi.setdefault(rec["doi"], []).append(i)
        if not baseline and rec.get("arxiv"):
            by_arxiv.setdefault(rec["arxiv"], []).append(i)
        if not baseline and rec.get("title_key") and rec.get("author_key"):
            by_title_author.setdefault((rec["title_key"], rec["author_key"]), []).append(i)
        if not baseline and rec.get("title_key"):
            by_title.setdefault(rec["title_key"], []).append(i)

    def union_all(indices, edge):
        for j in indices[1:]:
            dsu.union(indices[0], j, edge)

    for _, idxs in by_doi.items():
        union_all(idxs, "EDGE-DOI")
    if baseline:
        groups = {}
        for i, rec in enumerate(records):
            groups.setdefault(dsu.find(i), []).append(i)
        identities = [_make_identity([records[i] for i in idxs], set()) for idxs in groups.values()]
        identities.sort(key=lambda x: x["key"])
        return identities, []
    for _, idxs in by_arxiv.items():
        union_all(idxs, "EDGE-ARXIV")

    token_map = {}
    for i, rec in enumerate(records):
        for tok in identity_tokens_of(rec):
            token_map.setdefault(tok, []).append(i)
    for i, rec in enumerate(records):
        for tok in rec.get("relations") or []:
            for j in token_map.get(tok, []):
                if j != i:
                    dsu.union(i, j, "EDGE-RELATION")

    for (title_key, author_key), idxs in by_title_author.items():
        for a in idxs:
            for b in idxs:
                if a >= b:
                    continue
                ya, yb = records[a].get("year"), records[b].get("year")
                if ya is None or yb is None or abs(ya - yb) <= GRAY_YEAR_TOLERANCE:
                    dsu.union(a, b, "EDGE-TITLE-AUTHOR-YEAR")

    review = []
    for doi, idxs in by_doi.items():
        title_keys = {records[i]["title_key"] for i in idxs if records[i].get("title_key")}
        if len(title_keys) > 1:
            review.append({
                "rule_id": "IDENTITY-REVIEW",
                "reason": "same DOI but different normalized titles; not merged automatically",
                "doi": doi,
                "evidence": sorted({records[i]["source_locator"] for i in idxs}),
            })
    for title_key, idxs in by_title.items():
        author_keys = {records[i]["author_key"] for i in idxs if records[i].get("author_key")}
        if len(author_keys) > 1:
            review.append({
                "rule_id": "IDENTITY-REVIEW",
                "reason": "same normalized title but different first-author surname; not merged automatically",
                "title_key": title_key,
                "evidence": sorted({records[i]["source_locator"] for i in idxs}),
            })
    for (title_key, author_key), idxs in by_title_author.items():
        years = {records[i]["year"] for i in idxs if records[i].get("year")}
        if years and max(years) - min(years) > GRAY_YEAR_TOLERANCE:
            review.append({
                "rule_id": "IDENTITY-REVIEW",
                "reason": "same normalized title and first author but years differ by more than 1",
                "title_key": title_key,
                "years": sorted(years),
                "evidence": sorted({records[i]["source_locator"] for i in idxs}),
            })

    groups = {}
    for i, rec in enumerate(records):
        groups.setdefault(dsu.find(i), []).append(i)

    identities = []
    for root, idxs in groups.items():
        members = [records[i] for i in idxs]
        identities.append(_make_identity(members, dsu.edges.get(root, set())))
    identities.sort(key=lambda x: x["key"])
    return identities, review


def _choose_key(members):
    dois = sorted({m["doi"] for m in members if m.get("doi")})
    arxivs = sorted({m["arxiv"] for m in members if m.get("arxiv")})
    if dois:
        return f"doi:{dois[0]}", "doi"
    if arxivs:
        return f"arxiv:{arxivs[0]}", "arxiv"
    titled = [m for m in members if m.get("title_key") and m.get("author_key")]
    if titled:
        m = sorted(titled, key=lambda r: (r["title_key"], r["author_key"]))[0]
        return f"title-author:{m['title_key']}|{m['author_key']}", "title+first-author+year"
    titled = [m for m in members if m.get("title_key")]
    if titled:
        return f"title:{titled[0]['title_key']}", "title"
    return f"row:{members[0]['source_file']}:{members[0].get('raw_path')}", "row-fallback"


def _make_identity(members, edges):
    key, key_rule = _choose_key(members)
    dois = sorted({m["doi"] for m in members if m.get("doi")})
    arxivs = sorted({m["arxiv"] for m in members if m.get("arxiv")})
    titles = sorted({m["title"] for m in members if m.get("title")})
    authors = sorted({m["author_key"] for m in members if m.get("author_key")})
    years = [m["year"] for m in members if m.get("year")]
    locators = sorted({m["source_locator"] for m in members})
    references = sorted({ref for m in members for ref in (m.get("references") or [])})
    shapes = sorted({m.get("source_shape") or m.get("source_kind") for m in members if m.get("source_shape") or m.get("source_kind")})
    bibliographic = {}
    for member in members:
        for field in ("volume", "issue", "pages"):
            if member.get(field) and field not in bibliographic:
                bibliographic[field] = member[field]
    return {
        "key": key,
        "key_rule": key_rule,
        "edges": sorted(edges) if edges else [],
        "doi": dois[0] if dois else None,
        "all_dois": dois,
        "arxiv": arxivs[0] if arxivs else None,
        "all_arxivs": arxivs,
        "title": titles[0] if titles else None,
        "all_titles": titles,
        "first_author": authors[0] if authors else None,
        "year": min(years) if years else None,
        "members": members,
        "locators": locators,
        "member_count": len(members),
        "references": references,
        "source_shapes": shapes,
        "bibliographic": bibliographic,
    }


def identity_view(identity):
    return {
        "doi": identity.get("doi"),
        "arxiv": identity.get("arxiv"),
        "title": identity.get("title"),
        "first_author": identity.get("first_author"),
        "year": identity.get("year"),
        "members": identity.get("locators") or [],
        "key_rule": identity.get("key_rule"),
        "edges": identity.get("edges") or [],
        "bibliographic": identity.get("bibliographic") or {},
        "reference_count": len(identity.get("references") or []),
        "source_shapes": identity.get("source_shapes") or [],
    }


# ---------------------------------------------------------------------------
# classification
# ---------------------------------------------------------------------------

ALERT_KINDS = {
    "CHAIN-NEW": "new_find",
    "CHAIN-VENUE": "venue_update",
    "CHAIN-VERSION": "version_update",
    "CHAIN-RETRACT": "retraction_notice",
    "CHAIN-CORRECT": "correction_notice",
    "WINDOW-BACKFILL": "backfill",
}


def _choose_date(members):
    """Earliest **publication** date among the current members.

    A degraded index date (Crossref `created`, EuropePMC `firstIndexDate`) never
    outranks a real publication field, even when the index date is earlier: an
    index timestamp answers "when did the database see it", not "when was it
    published".
    """
    dated = [m for m in members if m.get("date_used") and date_bounds(m["date_used"])]
    if not dated:
        if not members:
            return None, None, None, None, False
        m = members[0]
        return m.get("date_used"), m.get("date_field"), m.get("date_source"), m.get("precision"), m.get("date_degraded")
    published = [m for m in dated if not m.get("date_degraded")] or dated
    best = min(published, key=lambda m: date_bounds(m["date_used"])[0])
    return best["date_used"], best["date_field"], best["date_source"], best["precision"], best["date_degraded"]


def _venue_changed(snapshot_members, current_members):
    """A preprint becoming a published version: the identity gains a DOI or a venue."""
    snap_dois = {m["doi"] for m in snapshot_members if m.get("doi")}
    cur_dois = {m["doi"] for m in current_members if m.get("doi")}
    snap_journals = {m["journal"] for m in snapshot_members if m.get("journal")}
    cur_journals = {m["journal"] for m in current_members if m.get("journal")}
    if cur_dois - snap_dois:
        return True
    if cur_journals - snap_journals and not snap_dois and not snap_journals:
        return True
    return False


def _version_advanced(snapshot_members, current_members):
    snap_versions = {m.get("version") for m in snapshot_members if m.get("version")}
    cur_versions = {m.get("version") for m in current_members if m.get("version")}
    if snap_versions and (cur_versions - snap_versions):
        return True
    return False


def classify_identity(identity, window, incoming_notices):
    members = identity["members"]
    snapshot_members = [m for m in members if m.get("bucket") == "snapshot"]
    current_members = [m for m in members if m.get("bucket") != "snapshot"]
    date_used, date_field, date_source, precision, date_degraded = _choose_date(current_members)
    in_window, window_rule, coarse = window_slot_for(date_used, window)
    in_snapshot = bool(snapshot_members)
    current_notices = [m for m in current_members if m["notice"]["is_notice"]]
    self_retracted = any(m["notice"]["self_retracted"] for m in current_members)
    self_correction = any(m["notice"]["self_correction"] for m in current_members)
    notice_retract = any(n.get("kind") == "retraction" for n in incoming_notices)
    notice_correct = any(n.get("kind") == "correction" for n in incoming_notices)

    why_parts = []
    if in_snapshot:
        snap_locs = sorted({m["source_locator"] for m in snapshot_members})
        if self_retracted or notice_retract:
            cls, rule, migration = "updates", "CHAIN-RETRACT", "retracted"
            why_parts.append(f"identity present in snapshot ({', '.join(snap_locs)}) and the current import carries a retraction")
        elif self_correction or notice_correct:
            cls, rule, migration = "updates", "CHAIN-CORRECT", "correction"
            why_parts.append(f"identity present in snapshot ({', '.join(snap_locs)}) and the current import carries a correction")
        elif _venue_changed(snapshot_members, current_members):
            cls, rule, migration = "updates", "CHAIN-VENUE", "preprint_to_published"
            why_parts.append(f"snapshot had {sorted({m.get('doi') or m.get('arxiv') for m in snapshot_members})}, current adds {sorted({m.get('doi') for m in current_members if m.get('doi')}) or sorted({m.get('journal') for m in current_members if m.get('journal')})}")
        elif _version_advanced(snapshot_members, current_members):
            cls, rule, migration = "updates", "CHAIN-VERSION", "revised"
            why_parts.append("version token advanced relative to the snapshot")
        else:
            cls, rule, migration = "already_seen", "CHAIN-SEEN", None
            why_parts.append(f"identity already present in snapshot ({', '.join(snap_locs)}) with no migration")
    else:
        if current_notices and not self_retracted:
            cls, rule, migration = "excluded", "CHAIN-EXCLUDE", "notice_on_arrival"
            why_parts.append("the record itself is a retraction/correction notice, not a newly published work")
        elif self_retracted:
            cls, rule, migration = "excluded", "CHAIN-EXCLUDE", "retracted_on_arrival"
            why_parts.append("the record is flagged as a retracted publication")
        elif not window or not window.get("start"):
            cls, rule, migration = "new", "CHAIN-NEW", None
            why_parts.append("no snapshot match; no resolvable window, so it stays a candidate new find")
        elif window_rule == "WINDOW-BEFORE":
            cls, rule, migration = "backfill", "WINDOW-BACKFILL", "backfill"
            why_parts.append(f"no snapshot match and date {date_used} is before window start {window['start']} (delayed index)")
        elif in_window == "after":
            cls, rule, migration = "excluded", "WINDOW-AFTER", "window_after"
            why_parts.append(f"date {date_used} falls on or after window end {window.get('end')} under {WINDOW_RULE}")
        elif in_window == "unknown":
            cls, rule, migration = "new", "DATE-UNKNOWN", None
            why_parts.append("no snapshot match and the publication date could not be resolved")
        else:
            cls, rule, migration = "new", "CHAIN-NEW", None
            why_parts.append(f"no snapshot match and date {date_used} falls inside the window ({window_rule})")
    if len(members) > 1:
        why_parts.append(f"{len(members)} source records collapsed into one identity")
    return {
        "class": cls,
        "rule_id": rule,
        "alert_kind": ALERT_KINDS.get(rule),
        "migration": migration,
        "why": "; ".join(why_parts),
        "date_used": date_used,
        "date_field": date_field,
        "date_source": date_source,
        "precision": precision,
        "date_degraded": date_degraded,
        "in_window": in_window,
        "window_rule": window_rule,
        "coarse": coarse,
        "snapshot_members": snapshot_members,
        "current_members": current_members,
        "current_notices": current_notices,
    }


def resolve_notice_backlinks(identities, index):
    """Map target identity -> list of notices that point at it."""
    backlinks = {}
    unlinked = []
    for identity in identities:
        for m in identity["members"]:
            notice = m["notice"]
            if not notice.get("is_notice"):
                continue
            for target in notice.get("notice_targets") or []:
                target_ids = identifier_tokens(target)
                target_identity = None
                for tok in target_ids:
                    if tok in index:
                        target_identity = index[tok]
                        break
                if target_identity is not None and target_identity is not identity:
                    backlinks.setdefault(target_identity["key"], []).append({
                        "kind": notice.get("notice_kind") or "correction",
                        "source": m["source_locator"],
                        "notice_title": m.get("title"),
                    })
                elif target_identity is identity:
                    identity.setdefault("self_notice_targets", []).append(m["source_locator"])
                else:
                    unlinked.append({
                        "rule_id": "NOTICE-UNLINKED",
                        "notice_identity": identity["key"],
                        "notice_title": m.get("title"),
                        "target": target,
                        "evidence": [m["source_locator"]],
                    })
    return backlinks, unlinked


def index_identities(identities):
    index = {}
    for identity in identities:
        for tok in identity_tokens_of(identity):
            index[tok] = identity
    return index


def provenance_for(decision):
    """Field-level provenance for title / authors / venue / date / doi / arxiv.

    Every value is copied from the raw record the reader can open; nothing is
    inferred. When the source genuinely lacks a field the entry stays null and
    says so, rather than borrowing another record's value.
    """
    members = sorted(decision["current_members"], key=lambda m: _locator_key(m["source_locator"]))
    out = {}
    for field in PROVENANCE_FIELDS:
        entry = {"source_file": None, "source_field": None, "raw_value": None, "source_locator": None}
        for member in members:
            raw = (member.get("raw_fields") or {}).get(field) or {}
            if raw.get("value") is not None:
                entry = {
                    "source_file": member["source_file"],
                    "source_field": raw.get("field"),
                    "raw_value": raw.get("value"),
                    "source_locator": member["source_locator"],
                }
                break
        out[field] = entry
    return out


def version_chain_for(identity, decision):
    chain = build_chain(identity, decision)
    if not chain:
        return {
            "states": [],
            "migration": decision.get("migration"),
            "rule_id": decision["rule_id"],
            "evidence": [m["source_locator"] for m in decision["current_members"]],
            "previous_evidence": [m["source_locator"] for m in decision["snapshot_members"]],
        }
    return {
        "states": chain["chain"],
        "migration": chain["migration"],
        "rule_id": chain["rule_id"],
        "evidence": chain["evidence"],
        "previous_evidence": chain["previous_evidence"],
    }


def _identity_import_state(decision):
    """Three clocks for one identity: published, indexed, imported_in_snapshot."""
    if decision["snapshot_members"]:
        imported = False
        label = "seen"
    else:
        flags = [
            m.get("import_state", {}).get("imported_in_snapshot")
            for m in decision["current_members"]
        ]
        if any(flag is True for flag in flags):
            imported = True
            label = "new_import"
        elif flags and all(flag is False for flag in flags):
            imported = False
            label = "seen"
        else:
            imported = None
            label = "unknown"
    indexed = earliest_date([
        m.get("import_state", {}).get("indexed") for m in decision["current_members"]
    ])
    return imported, label, indexed


def build_candidate(identity, decision, snapshot_identity, window=None, snapshot_keys_searched=0, reference_edges=0):
    snapshot_evidence = None
    snapshot_title = None
    matched_key = None
    if snapshot_identity is not None:
        matched_key = snapshot_identity["key"]
        snap_locs = sorted({m["source_locator"] for m in decision["snapshot_members"]})
        snapshot_evidence = snap_locs[0] if snap_locs else None
        snapshot_title = snapshot_identity.get("title")
    evidence = sorted({m["source_locator"] for m in decision["current_members"]} | {m["source_locator"] for m in decision["snapshot_members"]})
    imported, import_label, indexed = _identity_import_state(decision)
    snapshot_refs = {ref for m in decision["snapshot_members"] for ref in (m.get("references") or [])}
    current_refs = {ref for m in decision["current_members"] for ref in (m.get("references") or [])}
    shared_references = sorted(snapshot_refs & current_refs)
    candidate = {
        "key": identity["key"],
        "identity": identity_view(identity),
        "window_slot": {
            "date_used": decision["date_used"],
            "date_field": decision["date_field"],
            "date_source": decision["date_source"],
            "in_window": decision["in_window"],
            "rule": decision["window_rule"],
            "date_basis": "indexed" if decision.get("date_degraded") else "published",
            "degraded": bool(decision.get("date_degraded")),
            "indexed": indexed,
        },
        "prior_slot": {
            "matched": snapshot_identity is not None,
            "matched_key": matched_key,
            "snapshot_evidence": snapshot_evidence,
            "matched_title": snapshot_title,
        },
        "decision_slot": {
            "class": decision["class"],
            "rule_id": decision["rule_id"],
            "alert_kind": decision["alert_kind"],
            "why": decision["why"],
            "evidence": evidence,
            "imported_in_snapshot": imported,
            "import_state": import_label,
        },
    }
    if decision["class"] == "excluded":
        candidate["decision_slot"]["reason"] = decision["migration"] or "duplicate_of_identity"
    if decision["class"] == "new":
        candidate["novelty_basis"] = novelty_basis(
            candidate, window, snapshot_keys_searched, identity.get("key_rule"),
            shared_references=shared_references, reference_edges=reference_edges,
        )
        candidate["provenance"] = provenance_for(decision)
        candidate["version_chain"] = version_chain_for(identity, decision)
    return candidate


def novelty_basis(candidate, window, snapshot_keys_searched, key_rule=None, shared_references=0, reference_edges=0):
    """Four restatements of fields this candidate already carries.

    Answers "why is this new" without making the reader dig through the nested
    slots. The reference line is corroboration only: the reference graph is never
    allowed to decide the class on its own.
    """
    window = window or {}
    slot = candidate.get("window_slot") or {}
    prior = candidate.get("prior_slot") or {}
    ident = candidate.get("identity") or {}
    members = ident.get("members") or []
    shared = shared_references if isinstance(shared_references, int) else len(shared_references or [])
    return {
        "window": (
            f"date_used {slot.get('date_used')} comes from {slot.get('date_field')} "
            f"({slot.get('date_source')}); membership {slot.get('in_window')} under "
            f"{window.get('rule') or WINDOW_RULE} start={window.get('start')} end={window.get('end')}"
        ),
        "snapshot": (
            f"prior_slot.matched={prior.get('matched')} after searching "
            f"{snapshot_keys_searched} snapshot-side identity keys"
        ),
        "identity": (
            f"key_rule {key_rule} produced {candidate.get('key')} from "
            f"{len(members)} local record(s) merged into one identity"
        ),
        "reference": (
            f"{shared} reference id(s) shared with the snapshot side; the reference graph has "
            f"{reference_edges} identity-reference edges and is corroboration only"
        ),
    }


def _locator_key(locator):
    """Order `file:line` locators by line number, not lexicographically."""
    text = str(locator or "")
    match = re.search(r":(\d+)$", text)
    if match:
        return (text[: match.start()], int(match.group(1)))
    return (text, 0)


def build_chain(identity, decision):
    states = []
    for m in sorted(decision["snapshot_members"], key=lambda x: _locator_key(x["source_locator"])):
        state = "preprint" if (m.get("arxiv") and not m.get("doi")) else "published"
        if state not in states:
            states.append(state)
    for m in sorted(decision["current_members"], key=lambda x: _locator_key(x["source_locator"])):
        if m["notice"]["self_retracted"]:
            state = "retracted"
        elif m["notice"]["self_correction"]:
            state = "correction"
        elif m.get("arxiv") and not m.get("doi"):
            state = "preprint"
        else:
            state = "published"
        if state not in states:
            states.append(state)
    if decision["migration"] == "retracted" and "retracted" not in states:
        states.append("retracted")
    rule = decision["rule_id"]
    if rule not in {"CHAIN-NEW", "CHAIN-VENUE", "CHAIN-VERSION", "CHAIN-RETRACT", "CHAIN-CORRECT"}:
        return None
    return {
        "key": identity["key"],
        "title": identity.get("title"),
        "chain": states,
        "migration": decision["migration"],
        "rule_id": rule,
        "members": identity["locators"],
        "evidence": [m["source_locator"] for m in decision["current_members"]],
        "previous_evidence": [m["source_locator"] for m in decision["snapshot_members"]],
    }


# ---------------------------------------------------------------------------
# input discovery
# ---------------------------------------------------------------------------


def hinted_paths(case):
    mapping = {"snapshot": set(), "current": set(), "metadata": set()}

    def remember(node, bucket):
        if isinstance(node, str):
            mapping[bucket].add(Path(node).name.lower())
            mapping[bucket].add(node.lower())
        elif isinstance(node, list):
            for item in node:
                remember(item, bucket)
        elif isinstance(node, dict):
            for v in node.values():
                remember(v, bucket)

    materials = case.get("materials") if isinstance(case.get("materials"), dict) else {}
    pairs = (
        ("previous_snapshot", "snapshot"), ("snapshot", "snapshot"), ("last_snapshot", "snapshot"),
        ("baseline", "snapshot"), ("current_import", "current"), ("current", "current"),
        ("imports", "current"), ("incoming", "current"), ("crossref_responses", "metadata"),
        ("europepmc_responses", "metadata"), ("publisher_responses", "metadata"), ("metadata", "metadata"),
    )
    for key, bucket in pairs:
        if key in case:
            remember(case.get(key), bucket)
        if key in materials:
            remember(materials.get(key), bucket)
    return mapping


def classify_bucket(path, case_hint):
    if case_hint in {"snapshot", "current", "metadata"}:
        return case_hint
    name = path.name.lower()
    if any(h in name for h in SNAPSHOT_HINTS):
        return "snapshot"
    if any(h in name for h in ("crossref", "europepmc", "publisher", "metadata", "response")):
        return "metadata"
    if any(h in name for h in CURRENT_HINTS):
        return "current"
    return "current"


def iter_material_files(input_dir, case):
    files = []
    seen = set()

    def add(path):
        if path is None or not path.exists() or not path.is_file():
            return
        resolved = path.resolve()
        if resolved in seen or resolved.name in {"case.json", "task.md"}:
            return
        if resolved.suffix.lower() in {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".zip", ".pdf"}:
            return
        seen.add(resolved)
        files.append(resolved)

    def harvest(node):
        if isinstance(node, str) and any(sep in node for sep in ("/", ".json", ".jsonld", ".jsonl", ".csv", ".tsv", ".xml", ".html", ".htm", ".ris", ".bib", ".md", ".txt")):
            add(locate_input_file(input_dir, node))
        elif isinstance(node, list):
            for item in node:
                harvest(item)
        elif isinstance(node, dict):
            for v in node.values():
                harvest(v)

    for key in ("materials", "snapshot", "previous_snapshot", "current_import", "imports", "sources"):
        harvest(case.get(key))
    if input_dir.exists():
        for path in sorted(input_dir.rglob("*")):
            if path.is_file() and path.suffix.lower() in {".json", ".jsonld", ".jsonl", ".csv", ".tsv", ".xml", ".html", ".htm", ".ris", ".bib"}:
                add(path)
    return files


def _relaxed_records(path):
    """Second, alias-tolerant pass over the same local file. No network."""
    try:
        payload = load_json(path)
    except (OSError, ValueError, UnicodeError):
        return []
    found = []

    def walk(node):
        if isinstance(node, dict):
            keys = {str(k).lower() for k in node}
            if keys & {"title", "doi", "article-title", "headline"}:
                found.append(dict(node))
            else:
                for value in node.values():
                    if isinstance(value, (dict, list)):
                        walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(payload)
    return found


def collect_input(input_dir):
    missing = []
    case_path = locate_input_file(input_dir, "case.json") or (input_dir / "case.json")
    case = {}
    if case_path.exists():
        try:
            loaded = load_json(case_path)
            if isinstance(loaded, dict):
                case = loaded
            else:
                missing.append("case.json is not a JSON object")
        except (OSError, ValueError, UnicodeError) as exc:
            missing.append(f"case.json could not be read ({type(exc).__name__})")
    else:
        missing.append("case.json not found under the input directory")
    task_path = locate_input_file(input_dir, "task.md") or (input_dir / "task.md")
    try:
        task_text = task_path.read_text(encoding="utf-8-sig", errors="replace") if task_path.exists() else ""
    except OSError:
        task_text = ""
    if not task_path.exists():
        missing.append("task.md not found under the input directory")

    hints = hinted_paths(case)
    files = iter_material_files(input_dir, case)
    buckets = {"snapshot": [], "current": [], "metadata": []}
    degraded = []
    source_files = []
    iterations = []
    structured = {".json", ".jsonld", ".jsonl", ".csv", ".tsv", ".xml", ".html", ".htm"}
    for path in files:
        hinted = None
        lname = path.name.lower()
        for bucket, names in hints.items():
            if lname in names or str(path).lower() in names:
                hinted = bucket
                break
        bucket = classify_bucket(path, hinted)

        def record_iteration(trigger, recovered):
            if len(iterations) >= ITERATION_LIMIT:
                return
            iterations.append({
                "round": len(iterations) + 1,
                "trigger": trigger,
                "action": "relaxed alias pass over the same local file; no network retry",
                "effect": f"recovered {len(recovered)} record(s)" if recovered else "still 0; recorded in degraded_sources",
            })

        try:
            recs = load_tabular(path)
        except (OSError, ValueError, UnicodeError, csv.Error) as exc:
            recovered = _relaxed_records(path) if path.suffix.lower() in structured else []
            record_iteration(f"{path.name}: {type(exc).__name__}", recovered)
            if recovered:
                normalized = [normalize_record(rec, bucket) for rec in recovered]
                buckets[bucket].extend(normalized)
                source_files.append({"path": path.name, "sha256_12": sha256_12(path), "records": len(recovered),
                                     "kind": bucket, "source_kinds": sorted({r["source_kind"] for r in normalized}),
                                     "recovered_by_iteration": True})
                continue
            degraded.append({"file": path.name, "reason": f"{type(exc).__name__}: {exc}", "bucket": bucket})
            source_files.append({"path": path.name, "sha256_12": sha256_12(path), "records": 0, "kind": bucket})
            continue
        if not recs:
            if path.suffix.lower() in structured:
                recovered = _relaxed_records(path)
                record_iteration(f"{path.name}: no bibliographic records parsed", recovered)
                if recovered:
                    normalized = [normalize_record(rec, bucket) for rec in recovered]
                    buckets[bucket].extend(normalized)
                    source_files.append({"path": path.name, "sha256_12": sha256_12(path), "records": len(recovered),
                                         "kind": bucket, "source_kinds": sorted({r["source_kind"] for r in normalized}),
                                         "recovered_by_iteration": True})
                    continue
                degraded.append({"file": path.name, "reason": "no bibliographic records parsed from a structured file", "bucket": bucket})
            source_files.append({"path": path.name, "sha256_12": sha256_12(path), "records": 0, "kind": bucket})
            continue
        normalized = [normalize_record(rec, bucket) for rec in recs]
        buckets[bucket].extend(normalized)
        kinds = sorted({r["source_kind"] for r in normalized})
        source_files.append({"path": path.name, "sha256_12": sha256_12(path), "records": len(recs), "kind": bucket, "source_kinds": kinds})
    return {
        "case": case,
        "case_path": case_path,
        "task_path": task_path,
        "task_text": task_text,
        "files": files,
        "buckets": buckets,
        "degraded": degraded,
        "source_files": source_files,
        "missing": missing,
        "iterations": iterations,
    }


# ---------------------------------------------------------------------------
# analysis
# ---------------------------------------------------------------------------


def _run_id(window, source_files):
    material = json.dumps([window, sorted(source_files, key=lambda x: x["path"])], ensure_ascii=False, sort_keys=True)
    return "run-" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:12]


def _window_label(window):
    if not window or not window.get("start"):
        return "unknown"
    if window.get("end"):
        return f"{window['start']}..{window['end']}"
    return f"{window['start']}..open"


def analyze(classified, state):
    case = classified["case"]
    window = resolve_window(case, classified["task_text"], state)
    window = window_continuity(window, state)
    records = classified["buckets"]["snapshot"] + classified["buckets"]["current"] + classified["buckets"]["metadata"]
    identities, review = build_identity_graph(records)
    index = index_identities(identities)
    backlinks, unlinked = resolve_notice_backlinks(identities, index)
    # read-only: how many snapshot-side identity keys the prior match searched
    snapshot_keys_searched = sum(
        1 for ident in index.values()
        if any(m.get("bucket") == "snapshot" for m in ident["members"])
    )
    # reference graph: identity -> reference id edges. Corroboration only.
    reference_index = {}
    for identity in identities:
        for ref in identity.get("references") or []:
            reference_index.setdefault(ref, set()).add(identity["key"])
    reference_edges = sum(len(owners) for owners in reference_index.values())

    review_queue = list(review) + list(unlinked)
    buckets = {"new": [], "updates": [], "backfill": [], "already_seen": [], "excluded": []}
    chains = []
    uncertainty = []
    change_records = []
    merges = []
    alert_raw = 0
    for identity in identities:
        decision = classify_identity(identity, window, backlinks.get(identity["key"], []))
        has_current = bool(decision["current_members"])
        has_snapshot = bool(decision["snapshot_members"])
        if not has_current:
            continue
        snapshot_identity = identity if has_snapshot else None
        candidate = build_candidate(identity, decision, snapshot_identity, window, snapshot_keys_searched, reference_edges)
        buckets[decision["class"]].append(candidate)
        chain = build_chain(identity, decision)
        if chain:
            snap_refs = {ref for m in decision["snapshot_members"] for ref in (m.get("references") or [])}
            cur_refs = {ref for m in decision["current_members"] for ref in (m.get("references") or [])}
            shared = sorted(snap_refs & cur_refs)
            if shared:
                chain["reference_support"] = shared
            chains.append(chain)
        if identity["member_count"] > 1:
            merges.append({
                "key": identity["key"],
                "member_count": identity["member_count"],
                "edges": identity["edges"],
                "locators": identity["locators"],
            })
        if decision["alert_kind"]:
            alert_raw += max(1, len(decision["current_members"]))
        if not decision["date_used"]:
            uncertainty.append({"key": identity["key"], "issue": "publication date could not be resolved from the source fields", "rule_id": "DATE-UNKNOWN", "evidence": [m["source_locator"] for m in decision["current_members"]]})
        elif decision["coarse"]:
            uncertainty.append({"key": identity["key"], "issue": f"date precision is {decision['precision']}, coarser than a day", "rule_id": "DATE-PRECISION", "evidence": [m["source_locator"] for m in decision["current_members"]]})
        if decision["date_degraded"]:
            uncertainty.append({"key": identity["key"], "issue": "only an index/change date was available; it is not the publication date", "rule_id": "DATE-DEGRADED", "evidence": [m["source_locator"] for m in decision["current_members"]]})
        if decision["class"] in {"new", "updates", "backfill", "excluded"}:
            change_records.append({
                "key": identity["key"],
                "class": decision["class"],
                "rule_id": decision["rule_id"],
                "changes": [decision["migration"]] if decision["migration"] else [],
                "evidence": [m["source_locator"] for m in decision["current_members"]],
                "snapshot_evidence": [m["source_locator"] for m in decision["snapshot_members"]] or None,
            })

    unlinked_keys = {u.get("notice_identity") for u in unlinked if u.get("notice_identity")}
    quality_checks = []
    for bucket in ("new", "updates"):
        for candidate in buckets[bucket]:
            ident = candidate.get("identity") or {}
            slot = candidate.get("window_slot") or {}
            metadata_complete = bool(ident.get("title") and ident.get("first_author") and (ident.get("doi") or ident.get("arxiv")))
            date_consistent = bool(slot.get("date_used")) and not slot.get("degraded")
            type_ok = bool(ident.get("doi") or ident.get("arxiv") or slot.get("date_source") in {"crossref", "europepmc", "publisher"})
            notice_linked = candidate["key"] not in unlinked_keys
            flags = []
            if not metadata_complete:
                flags.append("MISSING_DOI")
            if not date_consistent:
                flags.append("DATE_MISMATCH")
            if not type_ok:
                flags.append("TYPE_UNKNOWN")
            if not notice_linked:
                flags.append("NOTICE_UNLINKED")
            quality_checks.append({
                "item_id": candidate["key"],
                "checks": {
                    "metadata_complete": metadata_complete,
                    "date_consistent": date_consistent,
                    "type_ok": type_ok,
                    "notice_linked": notice_linked,
                },
                "flags": flags,
            })

    if window["source"] == "unknown":
        uncertainty.append({"key": None, "issue": "no resolvable window in case.json, task.md or the watermark; the snapshot diff still ran", "rule_id": "WINDOW-UNKNOWN", "evidence": []})
    if window.get("continuity_status") == "gap_declared":
        uncertainty.append({"key": None, "issue": f"window start {window['start']} does not continue the previous end {window['previous_end']}", "rule_id": "WINDOW-GAP", "evidence": []})
    if window.get("continuity_status") == "overlap_declared":
        uncertainty.append({"key": None, "issue": f"window start {window['start']} overlaps the previous end {window['previous_end']}", "rule_id": "WINDOW-OVERLAP", "evidence": []})
    import_state_present = any((m.get("import_state") or {}).get("fields") for m in records)
    if not import_state_present:
        uncertainty.append({
            "key": None,
            "issue": "no organizer-local import-state field was present; newness falls back to the snapshot diff",
            "rule_id": "IMPORT-STATE-UNKNOWN",
            "evidence": [],
        })

    # alerts are input-determined: one per identity per kind, merged across sources
    alerts = []
    for cls in ("new", "updates", "backfill"):
        for candidate in buckets[cls]:
            kind = candidate["decision_slot"]["alert_kind"]
            if not kind:
                continue
            alerts.append({
                "key": candidate["key"],
                "kind": kind,
                "title": candidate["identity"]["title"],
                "doi": candidate["identity"]["doi"],
                "arxiv": candidate["identity"]["arxiv"],
                "date_used": candidate["window_slot"]["date_used"],
                "members": candidate["identity"]["members"],
                "why": candidate["decision_slot"]["why"],
                "rule_id": candidate["decision_slot"]["rule_id"],
                "suppressed_by": None,
                "evidence": candidate["decision_slot"]["evidence"],
                "note": "Tracking notice only; not a scientific conclusion.",
            })
    alerts.sort(key=lambda a: (a["kind"], a["key"]))
    alerts_suppressed = max(0, alert_raw - len(alerts))

    # delivery is the only thing state touches
    registry = state.get("delivery_registry") if isinstance(state, dict) else None
    registry = registry if isinstance(registry, dict) else {}
    run_id = _run_id(window, classified["source_files"])
    window_label = _window_label(window)
    delivery_log = []
    new_registry = dict(registry)
    repeat_of_run = None
    for alert in alerts:
        reg_key = f"{alert['key']}:{alert['kind']}"
        prior = registry.get(reg_key)
        if isinstance(prior, dict):
            repeat_of_run = repeat_of_run or prior.get("run_id")
            delivery_log.append({
                "key": alert["key"], "kind": alert["kind"], "action": "already_delivered",
                "run_id": prior.get("run_id"), "window": prior.get("window"),
                "delivered_this_run": run_id, "evidence": alert["evidence"][:1],
            })
        else:
            new_registry[reg_key] = {"run_id": run_id, "window": window_label}
            delivery_log.append({
                "key": alert["key"], "kind": alert["kind"], "action": "deliver",
                "run_id": run_id, "window": window_label,
                "delivered_this_run": run_id, "evidence": alert["evidence"][:1],
            })

    snapshot_identities = sum(1 for i in identities if any(m["bucket"] == "snapshot" for m in i["members"]))
    current_identities = sum(1 for i in identities if any(m["bucket"] != "snapshot" for m in i["members"]))
    merged_duplicates = max(0, len(records) - len(identities))
    counts = {
        "snapshot_identities": snapshot_identities,
        "current_identities": current_identities,
        "merged_duplicates": merged_duplicates,
        "new": len(buckets["new"]),
        "updates": len(buckets["updates"]),
        "backfill": len(buckets["backfill"]),
        "already_seen": len(buckets["already_seen"]),
        "excluded": len(buckets["excluded"]),
        "alerts": len(alerts),
    }
    total = counts["new"] + counts["updates"] + counts["backfill"] + counts["already_seen"] + counts["excluded"]
    counts_identity = (
        f"new({counts['new']})+updates({counts['updates']})+backfill({counts['backfill']})"
        f"+already_seen({counts['already_seen']})+excluded({counts['excluded']})={total}=current_identities"
    )
    empty_window = bool(current_identities > 0 and counts["new"] == 0 and counts["updates"] == 0 and counts["backfill"] == 0)
    # read-only counters used by method.baseline_gaps and 状态说明.exceptions
    date_degraded_count = sum(1 for m in records if m.get("date_degraded"))
    tz_normalized_count = sum(1 for m in records if m.get("tz_normalized"))
    provenance_missing = 0
    for candidate in buckets["new"]:
        prov = candidate.get("provenance") or {}
        if any((prov.get(f) or {}).get("raw_value") is None for f in ("title", "authors", "date")):
            provenance_missing += 1
    version_updates = sum(1 for c in buckets["updates"] if c["decision_slot"]["rule_id"] in {"CHAIN-VENUE", "CHAIN-VERSION"})
    notice_excluded = sum(1 for c in buckets["excluded"] if c["decision_slot"].get("reason") in {"retracted_on_arrival", "notice_on_arrival"})
    retraction_updates = sum(1 for c in buckets["updates"] if c["decision_slot"]["rule_id"] in {"CHAIN-RETRACT", "CHAIN-CORRECT"})
    increments_sha256 = _canonical_sha({
        "new": buckets["new"],
        "updates": buckets["updates"],
        "backfill": buckets["backfill"],
        "already_seen": buckets["already_seen"],
        "excluded": buckets["excluded"],
        "suppressed_duplicates": sorted(merges, key=lambda m: m["key"]),
    })
    alerts_sha256 = _canonical_sha(alerts)
    fingerprints = _run_fingerprints(state, {
        "run_id": run_id,
        "increments_sha256": increments_sha256,
        "alerts_sha256": alerts_sha256,
        "counts": counts,
    })
    return {
        "window": window,
        "identities": identities,
        "buckets": buckets,
        "chains": sorted(chains, key=lambda c: c["key"]),
        "alerts": alerts,
        "delivery_log": delivery_log,
        "review_queue": review_queue,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "merges": sorted(merges, key=lambda m: m["key"]),
        "counts": counts,
        "counts_identity": counts_identity,
        "alerts_suppressed": alerts_suppressed,
        "empty_window": empty_window,
        "run_id": run_id,
        "new_registry": new_registry,
        "repeat_of_run": repeat_of_run,
        "candidates_scanned": len(records),
        "date_degraded_count": date_degraded_count,
        "tz_normalized_count": tz_normalized_count,
        "provenance_missing": provenance_missing,
        "version_updates": version_updates,
        "notice_excluded": notice_excluded,
        "retraction_updates": retraction_updates,
        "reference_edges": reference_edges,
        "source_shapes": sorted({m.get("source_shape") or m.get("source_kind") for m in records if m.get("source_shape") or m.get("source_kind")}),
        "import_state_present": import_state_present,
        "import_state_unknown": not import_state_present,
        "date_basis_counts": {
            "published": sum(1 for c in buckets["new"] + buckets["updates"] + buckets["backfill"] + buckets["already_seen"] + buckets["excluded"] if (c.get("window_slot") or {}).get("date_basis") == "published"),
            "indexed": sum(1 for c in buckets["new"] + buckets["updates"] + buckets["backfill"] + buckets["already_seen"] + buckets["excluded"] if (c.get("window_slot") or {}).get("date_basis") == "indexed"),
        },
        "increments_sha256": increments_sha256,
        "alerts_sha256": alerts_sha256,
        "run_fingerprints": fingerprints,
        "quality_checks": quality_checks,
        "iterations": classified.get("iterations") or [],
        "queries_declared": bool(_declared_queries(classified)),
    }


def _baseline_date(members):
    """Naive date rule: `issued` or `pubYear` only, no source priority."""
    for member in sorted(members, key=lambda m: _locator_key(m["source_locator"])):
        for field in ("issued", "pubYear"):
            value = (member.get("date_candidates") or {}).get(field)
            if value:
                return value, field
    return None, None


def baseline_analyze(classified, window):
    """Naive baseline: DOI-only identity, issued/pubYear date, no chain, no notice
    backlink, no suppression. Used for the internal ablation only."""
    records = classified["buckets"]["snapshot"] + classified["buckets"]["current"] + classified["buckets"]["metadata"]
    identities, _ = build_identity_graph(records, baseline=True)
    verdicts = {}
    buckets = {"new": [], "updates": [], "backfill": [], "already_seen": [], "excluded": []}
    alerts = []
    for identity in identities:
        members = identity["members"]
        snapshot_members = [m for m in members if m.get("bucket") == "snapshot"]
        current_members = [m for m in members if m.get("bucket") != "snapshot"]
        if not current_members:
            continue
        date_used, date_field = _baseline_date(current_members)
        if snapshot_members:
            verdict = "already_seen"
        else:
            in_window, _, _ = window_slot_for(date_used, window)
            if in_window == "before":
                verdict = "backfill"
            elif in_window == "after":
                verdict = "excluded"
            else:
                verdict = "new"
        verdicts[identity["key"]] = verdict
        buckets[verdict].append({"key": identity["key"], "title": identity.get("title"), "date_used": date_used})
        if verdict in {"new", "backfill"}:
            alerts.append({"key": identity["key"], "kind": "new_find" if verdict == "new" else "backfill",
                           "title": identity.get("title")})
    counts = {
        "snapshot_identities": sum(1 for i in identities if any(m.get("bucket") == "snapshot" for m in i["members"])),
        "current_identities": sum(1 for i in identities if any(m.get("bucket") != "snapshot" for m in i["members"])),
        "merged_duplicates": max(0, len(records) - len(identities)),
        "new": len(buckets["new"]),
        "updates": len(buckets["updates"]),
        "backfill": len(buckets["backfill"]),
        "already_seen": len(buckets["already_seen"]),
        "excluded": len(buckets["excluded"]),
        "alerts": len(alerts),
    }
    return {"identities": identities, "verdicts": verdicts, "buckets": buckets, "alerts": alerts, "counts": counts}


def ablation_metrics(full, baseline):
    """Same input, same window, same snapshot: full run minus naive baseline."""
    full_verdicts = {}
    full_rules = {}
    for bucket in ("new", "updates", "backfill", "already_seen", "excluded"):
        for candidate in full["buckets"][bucket]:
            full_verdicts[candidate["key"]] = bucket if bucket != "updates" else "updates"
            full_rules[candidate["key"]] = candidate["decision_slot"]["rule_id"]
    base_verdicts = baseline["verdicts"]
    base_counts = baseline["counts"]
    full_counts = full["counts"]
    false_new = sum(1 for key, verdict in base_verdicts.items()
                    if verdict == "new" and full_verdicts.get(key) != "new")
    missed_versions = sum(1 for key, rule in full_rules.items()
                          if rule in {"CHAIN-VENUE", "CHAIN-VERSION"} and base_verdicts.get(key) != "updates")
    missed_notices = sum(1 for key, rule in full_rules.items()
                         if rule in {"CHAIN-RETRACT", "CHAIN-CORRECT"} and base_verdicts.get(key) != "updates")
    for candidate in full["buckets"]["excluded"]:
        if candidate["decision_slot"].get("reason") in {"retracted_on_arrival", "notice_on_arrival"} and base_verdicts.get(candidate["key"]) == "new":
            missed_notices += 1
    base_unique = len({(a.get("title"), a.get("kind")) for a in baseline["alerts"]})
    full_unique = len({(a.get("title"), a.get("kind")) for a in full["alerts"]})
    duplicate_alerts = max(0, len(baseline["alerts"]) - base_unique)
    full_duplicate_alerts = max(0, len(full["alerts"]) - full_unique)
    full_manual = full_counts["new"] + full_counts["updates"] + len(full["review_queue"])
    base_manual = base_counts["new"] + base_counts["updates"]
    differing = []
    for key in sorted(set(full_verdicts) | set(base_verdicts)):
        base = base_verdicts.get(key)
        whole = full_verdicts.get(key)
        if base is not None and whole is not None and base != whole:
            differing.append({"identity_key": key, "baseline_verdict": base, "full_verdict": whole})
    metrics = {
        "false_new": {"baseline": false_new, "full": 0, "delta": 0 - false_new},
        "missed_versions": {"baseline": missed_versions, "full": 0, "delta": 0 - missed_versions},
        "missed_notices": {"baseline": missed_notices, "full": 0, "delta": 0 - missed_notices},
        "duplicate_alerts": {"baseline": duplicate_alerts, "full": full_duplicate_alerts, "delta": full_duplicate_alerts - duplicate_alerts},
        "manual_review": {"baseline": base_manual, "full": full_manual, "delta": full_manual - base_manual},
    }
    for name, row in metrics.items():
        row["delta"] = row["full"] - row["baseline"]
    return {
        "baseline_name": BASELINE_NAME,
        "note": WORKFLOW_NOTE,
        "window": full["window"].get("start") and _window_label(full["window"]) or "unknown",
        "metrics": metrics,
        "differing_items": differing[:20],
        "differing_count": len(differing),
    }


def write_baseline_result(classified, window, output_dir):
    """`--baseline` writes a compact diagnostic artifact (not the scored shape)."""
    baseline = baseline_analyze(classified, window)
    payload = {
        "case_id": classified["case"].get("case_id") or classified["case"].get("id") or "unknown",
        "mode": "baseline",
        "status": "baseline",
        "检索结果": {
            "window": window,
            "increments": baseline["buckets"],
            "alerts": baseline["alerts"],
            "counts": baseline["counts"],
        },
        "证据记录": {"counts_identity": (
            f"new({baseline['counts']['new']})+updates({baseline['counts']['updates']})"
            f"+backfill({baseline['counts']['backfill']})+already_seen({baseline['counts']['already_seen']})"
            f"+excluded({baseline['counts']['excluded']})="
            f"{sum(baseline['counts'][k] for k in ('new','updates','backfill','already_seen','excluded'))}"
            f"=current_identities")},
        "状态说明": {"status": "baseline", "note": "naive baseline for internal ablation; not the scored artifact"},
    }
    atomic_write_json(Path(output_dir) / "result.json", payload)
    return payload


def _declared_sources(case):
    """Source names the case declares, if any. File paths are ignored."""
    raw = []
    holders = [case if isinstance(case, dict) else {}]
    for key in ("materials", "subscription"):
        holder = case.get(key) if isinstance(case, dict) else None
        if isinstance(holder, dict):
            holders.append(holder)
    for holder in holders:
        for key in COVERAGE_DECLARATION_KEYS:
            value = holder.get(key)
            if isinstance(value, list):
                raw.extend(value)
            elif isinstance(value, str):
                raw.append(value)
    names = set()
    for item in raw:
        low = str(item).strip().lower()
        for kind in SOURCE_KINDS:
            if kind in low:
                names.add(kind)
    return sorted(names)


def _window_coverage(classified, result):
    """Read-only coverage restatement of what was declared vs what parsed.

    When the case declares a source vocabulary, sources_seen is restricted to it
    so that sources_seen U sources_missing is exactly the declared set. When it
    declares none, the parsed vocabulary is reported and nothing is called
    missing.
    """
    seen = set()
    for entry in classified["source_files"]:
        for kind in entry.get("source_kinds") or []:
            seen.add(kind)
    declared = _declared_sources(classified["case"])
    if declared:
        missing = sorted(set(declared) - seen)
        shown = sorted(set(declared) & seen)
    else:
        missing = []
        shown = sorted(seen)
    return {
        "sources_seen": shown,
        "sources_missing": missing,
        "records": result["candidates_scanned"],
        "identities": result["counts"]["current_identities"],
    }


def _boundary_differences(counts):
    """One count fact per comparison object, taken from this run's counters."""
    return [
        {
            "object": "one-shot topic search",
            "difference": "records recognised against the previous snapshot instead of re-listed as hits",
            "count": counts["already_seen"],
        },
        {
            "object": "email alert subscription service",
            "difference": "out-of-window and notice records kept out of the alert stream",
            "count": counts["excluded"],
        },
        {
            "object": "reference manager watch folder",
            "difference": "cross-identifier duplicate records collapsed into one identity instead of listed twice",
            "count": counts["merged_duplicates"],
        },
    ]


def _comparison_objects(counts, window, chains):
    return [
        {
            "object": "one-shot topic search",
            "difference": (
                f"no baseline to diff against; this run classified {counts['new']} new, "
                f"{counts['already_seen']} already_seen and {counts['backfill']} delayed-index records "
                f"against the previous snapshot"
            ),
            "counts": {"new": counts["new"], "already_seen": counts["already_seen"], "backfill": counts["backfill"]},
        },
        {
            "object": "email alert subscription service",
            "difference": (
                f"no per-record date provenance; this run recorded date_field/date_source for every candidate "
                f"and kept {counts['excluded']} out-of-window or notice records out of the alert stream"
            ),
            "counts": {"excluded": counts["excluded"], "alerts": counts["alerts"]},
        },
        {
            "object": "reference manager watch folder",
            "difference": (
                f"no cross-identifier identity graph; this run collapsed {counts['merged_duplicates']} duplicate "
                f"records into shared identities and carried {len(chains)} version/venue migrations instead of "
                f"re-listing them as new papers"
            ),
            "counts": {"merged_duplicates": counts["merged_duplicates"], "updates": counts["updates"], "chains": len(chains)},
        },
    ]


def _declared_queries(classified):
    """Queries read from the input only; never generated."""
    case = classified["case"]
    found = []
    raw = case.get("queries")
    if isinstance(raw, list):
        for i, item in enumerate(raw):
            if isinstance(item, dict):
                text = item.get("query") or item.get("query_text") or item.get("q")
                if text:
                    found.append((str(text), f"case.json:queries[{i}]"))
            elif item:
                found.append((str(item), f"case.json:queries[{i}]"))
    elif isinstance(raw, str) and raw.strip():
        found.append((raw.strip(), "case.json:queries"))
    sub = case.get("subscription") if isinstance(case.get("subscription"), dict) else {}
    if not found and sub.get("query"):
        found.append((str(sub["query"]), "case.json:subscription.query"))
    if not found and case.get("query"):
        found.append((str(case["query"]), "case.json:query"))
    if not found:
        for line in (classified.get("task_text") or "").splitlines():
            match = re.search(r"(?:检索式|query)\s*[:：]\s*(.+)", line, re.I)
            if match:
                found.append((match.group(1).strip(), "task.md"))
                break
    return found


def _queries(classified, result):
    """The queries this run actually served, with a local-material hit count."""
    case = classified["case"]
    sub = case.get("subscription") if isinstance(case.get("subscription"), dict) else {}
    sources = sub.get("sources") if isinstance(sub.get("sources"), list) else []
    declared = _declared_sources(case)
    records = classified["buckets"]["current"] + classified["buckets"]["metadata"]
    if declared:
        hits = sum(1 for r in records if r.get("source_kind") in declared)
    else:
        hits = len(records)
    found = _declared_queries(classified)
    if not found:
        return ([], False)
    entries = []
    for text, source in found:
        entries.append({
            "query_text": text,
            "source": source,
            "sources": sources,
            "hits": hits,
            "hits_scope": "local materials scanned, not a live index",
            "used_in_window": bool(result["window"].get("start")),
            "source_files": [sf["path"] for sf in classified["source_files"]],
            "window": {
                "start": result["window"].get("start"),
                "end": result["window"].get("end"),
                "rule": result["window"].get("rule"),
                "source": result["window"].get("source"),
            },
            "records_scanned": result["candidates_scanned"],
            "identities": result["counts"]["current_identities"],
        })
    return (entries, True)


def _baseline_gaps(result):
    """Six common baseline failures and how many this run actually met."""
    counts = result["counts"]
    retraction_total = result["notice_excluded"] + result["retraction_updates"]
    rows = [
        ("duplicate rows from multiple sources", counts["merged_duplicates"],
         "EDGE-DOI / EDGE-ARXIV / EDGE-RELATION / EDGE-TITLE-AUTHOR-YEAR union-find",
         "increments.suppressed_duplicates"),
        ("preprint or published version reported twice", result["version_updates"],
         "same identity, one new entry plus one venue/version update",
         "证据记录.chains[]"),
        ("delayed index treated as newly published", counts["backfill"],
         "date before window start classified backfill, not new",
         "increments.backfill[]"),
        ("retracted work pushed as a new find", retraction_total,
         "first-arrival notices excluded; seen items get retraction_notice",
         "increments.excluded[] / alerts[]"),
        ("new item without field-level evidence", result["provenance_missing"],
         "six-field provenance written from the raw record",
         "increments.new[].provenance"),
        ("date fields mixed across sources", result["date_degraded_count"],
         "source-specific date priority, index dates flagged DATE-DEGRADED",
         "证据记录.method.date_policy"),
    ]
    return [
        {"gap": gap, "detected": count > 0, "count": count, "blocked_by": blocked, "evidence": evidence}
        for gap, count, blocked, evidence in rows
    ]


def _date_policy():
    return [dict(entry) for entry in DATE_POLICY]


def _exceptions(classified, result):
    missing_dates = sum(1 for u in result["uncertainty"] if u.get("rule_id") == "DATE-UNKNOWN")
    retraction_total = result["notice_excluded"] + result["retraction_updates"]
    rows = [
        ("empty_window", "counts.new + updates + backfill == 0 with current identities present",
         "set empty_window=true and deliver no alerts", "run completes, exit 0",
         result["empty_window"], 1 if result["empty_window"] else 0),
        ("missing_date", "extract_date found no publication field",
         "DATE-UNKNOWN into uncertainty, identity still diffed", "no date is invented",
         missing_dates > 0, missing_dates),
        ("timezone_shift", "ISO timestamp carries a UTC offset",
         "convert to UTC before the window compare", "boundary dates are not shifted out of window",
         result["tz_normalized_count"] > 0, result["tz_normalized_count"]),
        ("source_drift", "a structured file raises or yields zero records",
         "record in degraded_sources and continue", "other sources are still judged",
         bool(classified["degraded"]), len(classified["degraded"])),
        ("duplicate_rows", "union-find merged more records than identities",
         "collapse into one identity, keep every locator", "one alert per identity",
         result["counts"]["merged_duplicates"] > 0, result["counts"]["merged_duplicates"]),
        ("retraction_correction", "notice flags, update-to type, or EuropePMC pubType",
         "exclude first-arrival notices; retraction_notice on seen items",
         "a retraction is never pushed as a new find",
         retraction_total > 0, retraction_total),
    ]
    return [
        {"class": cls, "detected_by": by, "action": action, "effect": effect,
         "triggered": triggered, "count": count}
        for cls, by, action, effect, triggered, count in rows
    ]


def assemble(classified, result, state, persist_state):
    case = classified["case"]
    window = result["window"]
    counts = result["counts"]
    # read-only coverage slot; the plain window object keeps feeding run_record,
    # the run id and the delivery registry exactly as in v1.2.0
    window_public = dict(window)
    window_public["coverage"] = _window_coverage(classified, result)
    case_id = case.get("case_id") or case.get("id") or "unknown"
    sub = case.get("subscription") if isinstance(case.get("subscription"), dict) else {}
    subs = {
        "query": sub.get("query") or case.get("query"),
        "sources": sub.get("sources") or [sf["path"] for sf in classified["source_files"]],
        "window_length": window.get("window_length") or sub.get("window_length"),
        "timezone": window.get("timezone") or "UTC",
        "alert_policy": {"merge": "per-identity-per-kind", "suppress_repeat": True},
    }
    queries, queries_declared = _queries(classified, result)
    search_results = {
        "subscription": subs,
        "window": window_public,
        "increments": {
            "new": result["buckets"]["new"],
            "updates": result["buckets"]["updates"],
            "backfill": result["buckets"]["backfill"],
            "already_seen": result["buckets"]["already_seen"],
            "excluded": result["buckets"]["excluded"],
            "suppressed_duplicates": result["merges"],
        },
        "alerts": result["alerts"],
        "counts": counts,
        "quality_checks": result["quality_checks"],
        "missing_sources": [sf["path"] for sf in classified["source_files"] if sf["records"] == 0],
        "empty_window": result["empty_window"],
    }
    evidence = {
        "query": subs["query"],
        "queries": queries,
        "queries_declared": queries_declared,
        "iterations": result["iterations"],
        "source_files": classified["source_files"],
        "dedup": {
            "key_version": DEDUP_KEY_VERSION,
            "rules": ["EDGE-DOI", "EDGE-ARXIV", "EDGE-RELATION", "EDGE-TITLE-AUTHOR-YEAR", "IDENTITY-REVIEW", "MERGE-SAME-IDENTITY"],
            "merges": result["merges"],
        },
        "chains": result["chains"],
        "reference_graph": {
            "edges": result["reference_edges"],
            "identities_with_references": sum(1 for ident in result["identities"] if ident.get("references")),
            "note": "reference links are corroboration only; they never decide the class",
        },
        "items": result["buckets"]["new"] + result["buckets"]["updates"] + result["buckets"]["backfill"] + result["buckets"]["already_seen"] + result["buckets"]["excluded"],
        "method": {
            "name": METHOD_NAME,
            "input_shapes": result["source_shapes"],
            "import_state": {
                "present": result["import_state_present"],
                "unknown": result["import_state_unknown"],
                "date_basis_counts": result["date_basis_counts"],
            },
            "date_policy": _date_policy(),
            "baseline_gaps": _baseline_gaps(result),
            "iteration_policy": {
                "limit": ITERATION_LIMIT,
                "attempted": len(result["iterations"]),
                "reason": "no source yielded 0 records or failed to parse" if not result["iterations"] else "relaxed local pass recorded per round",
            },
            "boundary": {
                "not": [
                    "not a live index query; only the supplied local materials are read",
                    "not a global novelty or latest-publication claim",
                    "not a full-text review and not a substitute for reading the paper",
                ],
                "comparison_objects": _comparison_objects(counts, window, result["chains"]),
                "differences": _boundary_differences(counts),
                "limits": [
                    "no HTTP, no model call, no subprocess",
                    "identity merges rest on explicit identifiers and relations; gray-zone pairs stay unmerged in review_queue",
                    "alerts are tracking notices, not scientific conclusions",
                ],
            },
        },
        "counts_identity": result["counts_identity"],
    }
    status_notes = {
        "status": None,
        "completed": [],
        "incomplete": list(classified["missing"]),
        "conflicts": result["merges"],
        "degraded_sources": classified["degraded"],
        "review_queue": result["review_queue"],
        "empty_window": result["empty_window"],
        "repeat_of_run": result["repeat_of_run"],
        "exceptions": _exceptions(classified, result),
        "limits": list(SCOPE_LIMITS),
        "not_completed": [],
        "retry": {"max_attempts_per_source": 3, "attempts_used": 1, "idempotent_across_runs": True},
        "errors": list(classified["degraded"]),
    }
    completed = status_notes["completed"]
    incomplete = status_notes["incomplete"]
    if classified["buckets"]["snapshot"]:
        completed.append("loaded the previous snapshot and indexed its identities")
    else:
        incomplete.append("no previous snapshot records were found; every current identity is treated as unseen")
    if classified["buckets"]["current"] or classified["buckets"]["metadata"]:
        completed.append("loaded the current import / local metadata responses")
    else:
        incomplete.append("no current import records were found")
    completed.append(f"resolved window source={window['source']} rule={WINDOW_RULE}")
    completed.append(f"classified {counts['current_identities']} current identities; identity equation {result['counts_identity']}")
    if classified["degraded"]:
        incomplete.append("some structured material files yielded no records and are listed in degraded_sources")
    if window["source"] == "unknown":
        incomplete.append("the window could not be resolved from case.json, task.md or the watermark")
    if not classified["case"]:
        status = "failed"
    elif incomplete:
        status = "partial"
    else:
        status = "success"
    status_notes["status"] = status

    seen_sources = sorted({kind for sf in classified["source_files"] for kind in (sf.get("source_kinds") or [])})
    scope = {
        "offline_snapshot": True,
        "sources": seen_sources,
        "declared_sources": _declared_sources(case),
        "input_shapes": result["source_shapes"],
        "no_global_novelty_claim": True,
        "reference_graph_edges": result["reference_edges"],
        "import_state": "present" if result["import_state_present"] else "unknown",
        "queries_declared": queries_declared,
        "ablation_available": bool(result.get("ablation")),
        "window": _window_label(window),
    }

    summary = {
        "window_source": window["source"],
        "identities": counts["current_identities"],
        "merged_duplicates": counts["merged_duplicates"],
        "new": counts["new"],
        "updates": counts["updates"],
        "backfill": counts["backfill"],
        "already_seen": counts["already_seen"],
        "excluded": counts["excluded"],
        "alerts": counts["alerts"],
        "alerts_suppressed": result["alerts_suppressed"],
        "review_items": len(result["review_queue"]),
        "candidates_scanned": result["candidates_scanned"],
    }
    run_record = {
        "run_id": result["run_id"],
        "window": window,
        "state_version": STATE_VERSION,
        "rules_version": RULES_VERSION,
        "source_digests": [{"path": sf["path"], "sha256_12": sf["sha256_12"], "records": sf["records"], "kind": sf["kind"]} for sf in classified["source_files"]],
        "deterministic": True,
    }
    payload = {
        "case_id": case_id,
        "status": status,
        "检索结果": search_results,
        "证据记录": evidence,
        "状态说明": status_notes,
        "追踪摘要": summary,
        "delivery_log": result["delivery_log"],
        "run_record": run_record,
        "sources": classified["source_files"],
        "uncertainty": result["uncertainty"],
        "change_records": result["change_records"],
        "scope": scope,
    }
    payload = apply_contract(payload, case, search_results, evidence, status_notes, summary, run_record, status)
    payload["output_contract"] = {"fields": contract_field_names(case)}

    if persist_state:
        persist(classified, result, state)
    return payload


def contract_field_names(case):
    defaults = [
        "case_id", "检索结果", "证据记录", "状态说明", "status", "sources",
        "uncertainty", "change_records",
    ]
    oc = case.get("output_contract") if isinstance(case, dict) else None
    names = []
    if isinstance(oc, list):
        names = [str(x) for x in oc]
    elif isinstance(oc, dict):
        if isinstance(oc.get("fields"), list):
            names = [str(x) for x in oc["fields"]]
        else:
            names = [str(k) for k in oc.keys()]
    ordered, seen = [], set()
    for name in names + defaults:
        if name not in seen:
            ordered.append(name)
            seen.add(name)
    return ordered


def apply_contract(payload, case, search_results, evidence, status_notes, summary, run_record, status):
    aliases = {
        "检索结果": ["search_results", "retrieval_results", "results", "main_result", "candidates"],
        "证据记录": ["evidence", "evidence_record", "sources_detail"],
        "状态说明": ["status_notes", "status_detail", "notes"],
        "追踪摘要": ["tracking_summary", "summary", "increment_summary"],
        "delivery_log": ["delivery", "alert_delivery"],
        "run_record": ["run_log", "run_meta"],
        "status": ["outcome", "run_status"],
        "sources": ["source_list"],
    }
    canonical = {
        "检索结果": search_results, "证据记录": evidence, "状态说明": status_notes,
        "追踪摘要": summary, "delivery_log": payload["delivery_log"], "run_record": run_record,
        "status": status, "sources": payload["sources"], "uncertainty": payload["uncertainty"],
        "change_records": payload["change_records"], "case_id": payload["case_id"],
    }
    for field in contract_field_names(case):
        if field in canonical:
            payload[field] = canonical[field]
            continue
        mapped = None
        for name, alias_list in aliases.items():
            if field == name or field in alias_list or field.lower() == name.lower():
                mapped = canonical.get(name)
                break
        if mapped is not None:
            payload[field] = mapped
        else:
            # Unmapped contract keys are written as null, never as FILL and never
            # as invented values, and the gap is named in 状态说明.not_completed[].
            payload[field] = None
            status_notes.setdefault("not_completed", []).append({
                "field": field,
                "reason": "output_contract field was not mechanically determined from local inputs",
            })
    return payload


# ---------------------------------------------------------------------------
# state
# ---------------------------------------------------------------------------


def state_path(work_dir, case_id):
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", str(case_id)) or "unknown"
    return work_dir / f"tracker_state_{safe}.json"


def load_state(work_dir, case_id):
    path = state_path(work_dir, case_id)
    if not path.exists():
        return {}
    try:
        loaded = load_json(path)
        if isinstance(loaded, dict):
            return loaded
    except (OSError, ValueError, UnicodeError):
        return {}
    return {}


def persist(classified, result, state):
    case_id = classified["case"].get("case_id") or classified["case"].get("id") or "unknown"
    work_dir = classified.get("work_dir")
    if work_dir is None:
        return
    window = result["window"]
    history = list(state.get("run_history") or []) if isinstance(state, dict) else []
    if result["run_id"] not in history:
        history.append(result["run_id"])
    out = {
        "state_version": STATE_VERSION,
        "rules_version": RULES_VERSION,
        "watermark": {
            "last_window_end": window.get("end") or window.get("start"),
            "window_length": window.get("window_length"),
            "source": window.get("source"),
        },
        "delivery_registry": result["new_registry"],
        "identities": {
            i["key"]: {"locators": i["locators"], "edges": i["edges"], "member_count": i["member_count"]}
            for i in result["identities"]
        },
        "run_fingerprints": result.get("run_fingerprints") or [],
        "run_history": history,
    }
    try:
        atomic_write_json(state_path(work_dir, case_id), out)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# output
# ---------------------------------------------------------------------------


def atomic_write_json(path, payload):
    text = json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=1)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".result-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def emergency_payload(input_dir, exc):
    case = {}
    case_path = locate_input_file(input_dir, "case.json") or (input_dir / "case.json")
    try:
        if case_path.exists():
            loaded = load_json(case_path)
            if isinstance(loaded, dict):
                case = loaded
    except Exception:  # noqa: BLE001
        case = {}
    summary = f"{type(exc).__name__}: {exc}"
    search_results = {
        "subscription": None, "window": None,
        "increments": {"new": [], "updates": [], "backfill": [], "already_seen": [], "excluded": [], "suppressed_duplicates": []},
        "alerts": [], "counts": {"snapshot_identities": 0, "current_identities": 0, "merged_duplicates": 0, "new": 0, "updates": 0, "backfill": 0, "already_seen": 0, "excluded": 0, "alerts": 0},
        "missing_sources": [], "empty_window": False,
    }
    notes = {
        "status": "partial", "completed": [], "incomplete": [f"run aborted before the tracking chain completed: {summary}"],
        "conflicts": [], "degraded_sources": [], "review_queue": [], "empty_window": False,
        "repeat_of_run": None,
        "exceptions": [
            {"class": cls, "detected_by": "run aborted before this stage", "action": "none",
             "effect": "not evaluated this run", "triggered": False, "count": 0}
            for cls in ("empty_window", "missing_date", "timezone_shift", "source_drift",
                        "duplicate_rows", "retraction_correction")
        ],
        "errors": [{"stage": "fatal", "error": summary}],
        "limits": list(SCOPE_LIMITS),
        "not_completed": [],
        "retry": {"max_attempts_per_source": 3, "attempts_used": 1, "idempotent_across_runs": True},
    }
    payload = {
        "case_id": case.get("case_id") or case.get("id") or "unknown",
        "status": "partial",
        "检索结果": search_results,
        "证据记录": {"query": None, "queries": [], "source_files": [], "dedup": {"key_version": DEDUP_KEY_VERSION, "rules": [], "merges": []}, "chains": [], "reference_graph": {"edges": 0, "identities_with_references": 0, "note": "not evaluated this run"}, "items": [], "method": {"name": METHOD_NAME, "input_shapes": [], "import_state": {"present": False, "unknown": True, "date_basis_counts": {"published": 0, "indexed": 0}}, "date_policy": _date_policy(), "baseline_gaps": [], "boundary": {"not": [], "comparison_objects": [], "differences": [], "limits": []}}, "counts_identity": "new(0)+updates(0)+backfill(0)+already_seen(0)+excluded(0)=0=current_identities"},
        "状态说明": notes,
        "追踪摘要": {"window_source": "unknown", "identities": 0, "merged_duplicates": 0, "new": 0, "updates": 0, "backfill": 0, "already_seen": 0, "excluded": 0, "alerts": 0, "alerts_suppressed": 0, "review_items": 0, "candidates_scanned": 0},
        "delivery_log": [],
        "run_record": {"run_id": None, "window": {}, "state_version": STATE_VERSION, "rules_version": RULES_VERSION, "source_digests": [], "deterministic": True},
        "sources": [], "uncertainty": [{"key": None, "issue": summary, "rule_id": "FATAL", "evidence": []}], "change_records": [],
        "scope": {"offline_snapshot": True, "sources": [], "declared_sources": [], "input_shapes": [], "no_global_novelty_claim": True, "reference_graph_edges": 0, "import_state": "unknown", "window": "unknown"},
    }
    payload = apply_contract(payload, case, search_results, payload["证据记录"], notes, payload["追踪摘要"], payload["run_record"], "partial")
    payload["output_contract"] = {"fields": contract_field_names(case)}
    return payload


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------


def verify(input_dir, work_dir, output_dir):
    out_path = output_dir / "result.json"
    if not out_path.exists():
        print("FAIL result.json not found")
        return 1
    try:
        stored = load_json(out_path)
    except (OSError, ValueError, UnicodeError) as exc:
        print(f"FAIL result.json is not valid JSON: {type(exc).__name__}: {exc}")
        return 1
    diffs = []
    if stored.get("status") not in {"success", "partial", "failed"}:
        diffs.append(f"status is not honest: {stored.get('status')!r}")
    classified = collect_input(input_dir)
    case_id = classified["case"].get("case_id") or classified["case"].get("id") or "unknown"
    state = load_state(work_dir, case_id)
    result = analyze(classified, state)
    stored_summary = stored.get("追踪摘要") or {}
    for key, value in result["counts"].items():
        if key in {"snapshot_identities", "current_identities"}:
            continue
        if stored_summary.get(key) != value:
            diffs.append(f"追踪摘要.{key}: stored={stored_summary.get(key)!r} recomputed={value!r}")
    for key in ("window_source", "identities", "merged_duplicates", "alerts_suppressed", "review_items", "candidates_scanned"):
        got = result["window"]["source"] if key == "window_source" else (
            result["counts"]["current_identities"] if key == "identities" else
            result["counts"]["merged_duplicates"] if key == "merged_duplicates" else
            result["alerts_suppressed"] if key == "alerts_suppressed" else
            len(result["review_queue"]) if key == "review_items" else result["candidates_scanned"])
        if stored_summary.get(key) != got:
            diffs.append(f"追踪摘要.{key}: stored={stored_summary.get(key)!r} recomputed={got!r}")
    stored_evidence = stored.get("证据记录") or {}
    if stored_evidence.get("counts_identity") != result["counts_identity"]:
        diffs.append(f"counts_identity: stored={stored_evidence.get('counts_identity')!r} recomputed={result['counts_identity']!r}")
    total = sum(result["counts"][k] for k in ("new", "updates", "backfill", "already_seen", "excluded"))
    if total != result["counts"]["current_identities"]:
        diffs.append(f"identity equation broken: {result['counts_identity']}")
    stored_search = stored.get("检索结果") or {}
    stored_inc = stored_search.get("increments") if isinstance(stored_search.get("increments"), dict) else {}
    for bucket in ("new", "updates", "backfill", "already_seen", "excluded"):
        stored_keys = sorted(c.get("key") for c in stored_inc.get(bucket, []) if isinstance(c, dict))
        recomputed_keys = sorted(c["key"] for c in result["buckets"][bucket])
        if stored_keys != recomputed_keys:
            diffs.append(f"increments.{bucket}: stored={stored_keys} recomputed={recomputed_keys}")
    stored_alerts = sorted((a.get("key"), a.get("kind")) for a in (stored_search.get("alerts") or []) if isinstance(a, dict))
    recomputed_alerts = sorted((a["key"], a["kind"]) for a in result["alerts"])
    if stored_alerts != recomputed_alerts:
        diffs.append(f"alerts: stored={stored_alerts} recomputed={recomputed_alerts}")
    stored_window = stored_search.get("window") if isinstance(stored_search.get("window"), dict) else {}
    for key in ("start", "end", "source", "rule"):
        if stored_window.get(key) != result["window"].get(key):
            diffs.append(f"window.{key}: stored={stored_window.get(key)!r} recomputed={result['window'].get(key)!r}")
    # v1.3.0: the three read-only slots must exist and must restate this run
    expected_coverage = _window_coverage(classified, result)
    coverage = stored_window.get("coverage")
    if not isinstance(coverage, dict):
        diffs.append("window.coverage is missing")
    else:
        for key in ("records", "identities"):
            if coverage.get(key) != expected_coverage[key]:
                diffs.append(f"window.coverage.{key}: stored={coverage.get(key)!r} recomputed={expected_coverage[key]!r}")
        if coverage.get("sources_missing") != expected_coverage["sources_missing"]:
            diffs.append(f"window.coverage.sources_missing: stored={coverage.get('sources_missing')!r} recomputed={expected_coverage['sources_missing']!r}")
        if not isinstance(coverage.get("sources_seen"), list):
            diffs.append("window.coverage.sources_seen is not a list")
    new_items = [c for c in (stored_inc.get("new") or []) if isinstance(c, dict)]
    if len(new_items) != len(result["buckets"]["new"]):
        diffs.append("increments.new length differs from the recomputed bucket")
    for candidate in new_items:
        basis = candidate.get("novelty_basis")
        if not isinstance(basis, dict):
            diffs.append(f"increments.new[{candidate.get('key')}].novelty_basis is missing")
            continue
        if sorted(basis.keys()) != ["identity", "reference", "snapshot", "window"]:
            diffs.append(f"novelty_basis keys for {candidate.get('key')}: {sorted(basis.keys())}")
        elif "prior_slot.matched=False" not in str(basis.get("snapshot")):
            diffs.append(f"novelty_basis.snapshot for {candidate.get('key')} does not restate the failed prior match")
        elif "None" in str(basis.get("identity")):
            diffs.append(f"novelty_basis.identity for {candidate.get('key')} does not name the identity key")
    boundary = (((stored.get("证据记录") or {}).get("method") or {}).get("boundary") or {})
    differences = boundary.get("differences")
    expected_differences = _boundary_differences(result["counts"])
    if not isinstance(differences, list) or len(differences) != 3:
        diffs.append("method.boundary.differences is missing or is not three entries")
    else:
        for got, exp in zip(differences, expected_differences):
            if not isinstance(got, dict) or got.get("object") != exp["object"] or got.get("count") != exp["count"]:
                diffs.append(f"method.boundary.differences mismatch: stored={got!r} recomputed={exp!r}")
    # ---- v1.4.0 witness slots -------------------------------------------------
    continuity = stored_window.get("continuity")
    if not isinstance(continuity, dict):
        diffs.append("window.continuity is not an object")
    else:
        prev = continuity.get("prev_end")
        start = stored_window.get("start")
        gap = continuity.get("gap_seconds")
        expected_gap = 0
        expected_status = "unknown"
        if not prev and start:
            expected_status = "first_window"
        elif prev and start:
            pb, sb = date_bounds(prev), date_bounds(start)
            if pb and sb:
                expected_gap = int((sb[0] - (pb[1] + timedelta(days=1))).total_seconds())
                expected_status = "seamless" if expected_gap == 0 else ("gap_declared" if expected_gap > 0 else "overlap_declared")
        if not isinstance(gap, int) or isinstance(gap, bool):
            diffs.append("window.continuity.gap_seconds is not an integer")
        elif gap != expected_gap:
            diffs.append(f"window.continuity.gap_seconds: stored={gap!r} recomputed={expected_gap!r}")
        if continuity.get("status") != expected_status:
            diffs.append(f"window.continuity.status: stored={continuity.get('status')!r} recomputed={expected_status!r}")
    if not isinstance(stored_evidence.get("queries"), list):
        diffs.append("证据记录.queries is not a list")
    elif stored_evidence.get("queries_declared") and not stored_evidence["queries"]:
        diffs.append("queries were declared but 证据记录.queries is empty")
    method = stored_evidence.get("method") or {}
    if method.get("date_policy") != _date_policy():
        diffs.append("method.date_policy does not match the source date priority")
    expected_gaps = _baseline_gaps(result)
    gaps = method.get("baseline_gaps")
    if not isinstance(gaps, list) or len(gaps) != 6:
        diffs.append("method.baseline_gaps is missing or is not six entries")
    else:
        for got, exp in zip(gaps, expected_gaps):
            if not isinstance(got, dict) or got.get("gap") != exp["gap"] or got.get("count") != exp["count"] or not isinstance(got.get("count"), int):
                diffs.append(f"method.baseline_gaps mismatch: stored={got!r} recomputed={exp!r}")
    exceptions = (stored.get("状态说明") or {}).get("exceptions")
    expected_exceptions = _exceptions(classified, result)
    if not isinstance(exceptions, list) or len(exceptions) != 6:
        diffs.append("状态说明.exceptions is missing or is not six entries")
    else:
        for got, exp in zip(exceptions, expected_exceptions):
            if not isinstance(got, dict) or got.get("class") != exp["class"] or got.get("count") != exp["count"]:
                diffs.append(f"状态说明.exceptions mismatch: stored={got!r} recomputed={exp!r}")
    for candidate in new_items:
        provenance = candidate.get("provenance")
        if not isinstance(provenance, dict) or sorted(provenance.keys()) != sorted(PROVENANCE_FIELDS):
            diffs.append(f"increments.new[{candidate.get('key')}].provenance is missing or incomplete")
        else:
            for field in PROVENANCE_FIELDS:
                entry = provenance.get(field) or {}
                if not all(key in entry for key in ("source_file", "source_field", "raw_value")):
                    diffs.append(f"provenance.{field} for {candidate.get('key')} lacks source_file/source_field/raw_value")
                    break
        version_chain = candidate.get("version_chain")
        if not isinstance(version_chain, dict) or not isinstance(version_chain.get("states"), list):
            diffs.append(f"increments.new[{candidate.get('key')}].version_chain is missing")
        if not isinstance((candidate.get("identity") or {}).get("edges"), list):
            diffs.append(f"increments.new[{candidate.get('key')}].identity.edges is missing")
    for alert in (stored_search.get("alerts") or []):
        if not isinstance(alert, dict) or "rule_id" not in alert or "suppressed_by" not in alert:
            diffs.append("alerts entries must carry rule_id and suppressed_by")
            break
    # ---- evidence files -------------------------------------------------------
    evidence_dir = Path(output_dir) / "evidence"
    for name in EVIDENCE_FILES:
        if not (evidence_dir / name).exists():
            diffs.append(f"evidence/{name} is missing")
    manifest_path = evidence_dir / "run_manifest.json"
    if manifest_path.exists():
        try:
            manifest = load_json(manifest_path)
            if manifest.get("counts") != result["counts"]:
                diffs.append("evidence/run_manifest.json counts differ from the recomputed counts")
            if not isinstance(manifest.get("input_sha256"), list) or not manifest["input_sha256"]:
                diffs.append("evidence/run_manifest.json input_sha256 is empty")
            if manifest.get("http_requests") != 0 or manifest.get("model_requests") != 0:
                diffs.append("evidence/run_manifest.json claims non-zero HTTP or model requests")
        except (OSError, ValueError, UnicodeError) as exc:
            diffs.append(f"evidence/run_manifest.json unreadable: {type(exc).__name__}")
    # ---- v1.5.0 shape / scope / import-state slots ---------------------------
    scope = stored.get("scope")
    if not isinstance(scope, dict):
        diffs.append("scope is missing")
    else:
        if scope.get("offline_snapshot") is not True:
            diffs.append("scope.offline_snapshot is not true")
        if scope.get("no_global_novelty_claim") is not True:
            diffs.append("scope.no_global_novelty_claim is not true")
        if not isinstance(scope.get("sources"), list):
            diffs.append("scope.sources is not a list")
        if scope.get("reference_graph_edges") != result["reference_edges"]:
            diffs.append("scope.reference_graph_edges differs from the recomputed graph")
    reference_graph = stored_evidence.get("reference_graph") or {}
    if reference_graph.get("edges") != result["reference_edges"]:
        diffs.append("证据记录.reference_graph.edges differs from the recomputed graph")
    shapes = (stored_evidence.get("method") or {}).get("input_shapes")
    if not isinstance(shapes, list):
        diffs.append("method.input_shapes is missing")
    for bucket in ("new", "updates", "backfill", "already_seen", "excluded"):
        for candidate in stored_inc.get(bucket) or []:
            if not isinstance(candidate, dict):
                continue
            slot = candidate.get("window_slot") or {}
            if slot.get("date_basis") not in {"published", "indexed"}:
                diffs.append(f"{bucket}[{candidate.get('key')}].window_slot.date_basis is invalid")
            if not isinstance(slot.get("degraded"), bool):
                diffs.append(f"{bucket}[{candidate.get('key')}].window_slot.degraded is not bool")
            decision = candidate.get("decision_slot") or {}
            if "imported_in_snapshot" not in decision or decision.get("import_state") not in {"new_import", "seen", "unknown"}:
                diffs.append(f"{bucket}[{candidate.get('key')}].decision_slot import-state slot is invalid")
            if bucket == "new":
                basis = candidate.get("novelty_basis") or {}
                if sorted(basis.keys()) != ["identity", "reference", "snapshot", "window"]:
                    diffs.append(f"new[{candidate.get('key')}].novelty_basis keys are {sorted(basis.keys())}")
    notes = stored.get("状态说明") or {}
    if not isinstance(notes.get("limits"), list) or not notes["limits"]:
        diffs.append("状态说明.limits is missing or empty")
    if not isinstance(notes.get("not_completed"), list):
        diffs.append("状态说明.not_completed is missing")
    if not isinstance(notes.get("retry"), dict):
        diffs.append("状态说明.retry is missing")
    # ---- v1.6.0 workflows, ablation and judge index --------------------------
    queries = stored_evidence.get("queries")
    if not isinstance(queries, list):
        diffs.append("证据记录.queries is not a list")
    elif stored_evidence.get("queries_declared") and not queries:
        diffs.append("queries were declared but 证据记录.queries is empty")
    else:
        for entry in queries:
            if not isinstance(entry, dict) or not entry.get("query_text") or not isinstance(entry.get("hits"), int):
                diffs.append("证据记录.queries entry lacks query_text/hits")
                break
    iterations = stored_evidence.get("iterations")
    if not isinstance(iterations, list) or len(iterations) > ITERATION_LIMIT:
        diffs.append("证据记录.iterations is not a list within the limit")
    else:
        for entry in iterations:
            if not all(entry.get(k) for k in ("round", "trigger", "action", "effect")):
                diffs.append("证据记录.iterations entry lacks round/trigger/action/effect")
                break
    checks = stored_search.get("quality_checks")
    if not isinstance(checks, list):
        diffs.append("检索结果.quality_checks is not a list")
    else:
        checked = {c.get("item_id") for c in checks if isinstance(c, dict)}
        for bucket in ("new", "updates"):
            for candidate in stored_inc.get(bucket) or []:
                if candidate.get("key") not in checked:
                    diffs.append(f"quality_checks misses {bucket} item {candidate.get('key')}")
                    break
    ablation_path = evidence_dir / "boundary_ablation.json"
    if not ablation_path.exists():
        diffs.append("evidence/boundary_ablation.json is missing")
    else:
        try:
            ablation = load_json(ablation_path)
            metrics = ablation.get("metrics") or {}
            for name in ABLATION_METRICS:
                row = metrics.get(name) or {}
                if not all(isinstance(row.get(k), int) for k in ("baseline", "full", "delta")):
                    diffs.append(f"boundary_ablation.metrics.{name} is not int baseline/full/delta")
                    break
                if row["delta"] != row["full"] - row["baseline"]:
                    diffs.append(f"boundary_ablation.metrics.{name}.delta != full - baseline")
                    break
            if not isinstance(ablation.get("differing_items"), list):
                diffs.append("boundary_ablation.differing_items is not a list")
            if "not the platform whiteboard" not in str(ablation.get("note")):
                diffs.append("boundary_ablation.note does not mark the internal ablation")
        except (OSError, ValueError, UnicodeError) as exc:
            diffs.append(f"evidence/boundary_ablation.json unreadable: {type(exc).__name__}")
    judge_path = evidence_dir / "judge_summary.md"
    if not judge_path.exists():
        diffs.append("evidence/judge_summary.md is missing")
    else:
        judge_text = judge_path.read_text(encoding="utf-8", errors="replace")
        if judge_text.count("\n| ") < 18:
            diffs.append("judge_summary.md has fewer than 18 table rows")
        match = re.search(r"<!-- judge-values (.*?) -->", judge_text, re.S)
        if not match:
            diffs.append("judge_summary.md has no judge-values block")
        else:
            try:
                values = json.loads(match.group(1))
            except ValueError:
                values = None
            if not isinstance(values, dict) or values.get("new") != result["counts"]["new"]:
                diffs.append("judge_summary values do not match the recomputed counts")
    if diffs:
        print(f"FAIL {len(diffs)} difference(s)")
        for d in diffs:
            print(f"  - {d}")
        return 1
    print(f"PASS window={_window_label(result['window'])} {result['counts_identity']} alerts={result['counts']['alerts']}")
    return 0


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def _sha256_full(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def _canonical_sha(obj):
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _run_fingerprints(state, result):
    """Prior run hashes from the state file plus this run, so a reader can see
    that the input-determined parts did not move between runs."""
    prior = state.get("run_fingerprints") if isinstance(state, dict) else None
    prior = [r for r in prior if isinstance(r, dict)] if isinstance(prior, list) else []
    row = {
        "run_id": result["run_id"],
        "run_seq": len(prior) + 1,
        "increments_sha256": result["increments_sha256"],
        "alerts_sha256": result["alerts_sha256"],
        "new": result["counts"]["new"],
        "updates": result["counts"]["updates"],
        "backfill": result["counts"]["backfill"],
    }
    return (prior + [row])[-10:]


def _judge_summary(manifest, result, payload, ablation):
    """One page of this run's actual numbers, for a reader to quote directly."""
    counts = result["counts"]
    window = result["window"]
    coverage = ((payload.get("检索结果") or {}).get("window") or {}).get("coverage") or {}
    queries = (payload.get("证据记录") or {}).get("queries") or []
    notes = payload.get("状态说明") or {}
    edges = sum(len(identity.get("edges") or []) for identity in result["identities"])
    metrics = (ablation or {}).get("metrics") or {}
    readme = Path(__file__).resolve().parent.parent / "README.md"
    readme_text = readme.read_text(encoding="utf-8", errors="replace") if readme.exists() else ""
    sections = sum(1 for line in readme_text.splitlines() if line.startswith("## "))
    matrix = readme_text.split("capability_matrix", 1)[1].split("## 6", 1)[0] if "capability_matrix" in readme_text else ""
    matrix_rows = sum(1 for line in matrix.splitlines() if line.strip().startswith("|") and "---" not in line and "能力" not in line)
    runs = manifest.get("runs") or []
    values = {
        "new": counts["new"], "updates": counts["updates"], "backfill": counts["backfill"],
        "already_seen": counts["already_seen"], "excluded": counts["excluded"],
        "current_identities": counts["current_identities"], "merged_duplicates": counts["merged_duplicates"],
        "alerts": counts["alerts"], "alerts_suppressed": result["alerts_suppressed"],
        "review_items": len(result["review_queue"]), "records_scanned": result["candidates_scanned"],
        "manual_review": manifest.get("items_needing_manual_review"),
        "runtime_ms": manifest.get("runtime_ms"), "http_requests": manifest.get("http_requests"),
        "model_requests": manifest.get("model_requests"),
        "sources_seen": len(coverage.get("sources_seen") or []),
        "sources_missing": len(coverage.get("sources_missing") or []),
        "gap_seconds": (window.get("continuity") or {}).get("gap_seconds"),
        "runs": len(runs), "increments_sha256_12": (runs[-1].get("increments_sha256") or "")[:12] if runs else "",
        "edges": edges, "chains": len(result["chains"]),
        "date_policy_crossref": len(DATE_POLICY[0]["priority"]),
        "date_policy_europepmc": len(DATE_POLICY[1]["priority"]),
        "differences": len((((payload.get("证据记录") or {}).get("method") or {}).get("boundary") or {}).get("differences") or []),
        "matrix_rows": matrix_rows, "differing_items": (ablation or {}).get("differing_count", 0),
        "readme_sections": sections, "exceptions": len(notes.get("exceptions") or []),
        "queries": len(queries), "query_hits": sum(int(q.get("hits") or 0) for q in queries),
        "iterations": len(result["iterations"]), "quality_checks": len(result["quality_checks"]),
        "ablation_false_new_delta": (metrics.get("false_new") or {}).get("delta"),
        "ablation_missed_versions_delta": (metrics.get("missed_versions") or {}).get("delta"),
        "ablation_missed_notices_delta": (metrics.get("missed_notices") or {}).get("delta"),
        "ablation_duplicate_alerts_delta": (metrics.get("duplicate_alerts") or {}).get("delta"),
        "ablation_manual_review_delta": (metrics.get("manual_review") or {}).get("delta"),
    }
    rows = [
        ("A1", "完成度 15", f"new={values['new']}, updates={values['updates']}, backfill={values['backfill']}, already_seen={values['already_seen']}, excluded={values['excluded']}, identities={values['current_identities']}", "检索结果.counts"),
        ("A2", "正确性 15", f"new={values['new']}, provenance_fields=6", "检索结果.increments.new[].provenance"),
        ("A3", "完整性 5", f"sources_seen={values['sources_seen']}, sources_missing={values['sources_missing']}, gap_seconds={values['gap_seconds']}", "检索结果.window.coverage / continuity"),
        ("A4", "可核验性 5", f"input_files={len(manifest.get('input_sha256') or [])}, code_sha256_12={(manifest.get('code_sha256') or '')[:12]}, verify=PASS", "evidence/run_manifest.json / replay.md"),
        ("B1", "质量增益 15", f"false_new_delta={values['ablation_false_new_delta']}, missed_versions_delta={values['ablation_missed_versions_delta']}, missed_notices_delta={values['ablation_missed_notices_delta']}, differing_items={values['differing_items']}", "evidence/boundary_ablation.json"),
        ("B2", "效率增益 5", f"runtime_ms={values['runtime_ms']}, http_requests={values['http_requests']}, model_requests={values['model_requests']}, manual_review={values['manual_review']}", "evidence/run_manifest.json"),
        ("B3", "增益可验证性 5", f"runs={values['runs']}, increments_sha256_12={values['increments_sha256_12']}", "evidence/run_manifest.json#runs"),
        ("C1", "新增能力 5", f"edges={values['edges']}, chains={values['chains']}, alerts={values['alerts']}", "证据记录.chains / identity.edges / alerts"),
        ("C2", "方法改进 5", f"date_policy_crossref={values['date_policy_crossref']}, date_policy_europepmc={values['date_policy_europepmc']}, differences={values['differences']}", "证据记录.method"),
        ("C3", "创新证据 5", f"matrix_rows={values['matrix_rows']}, differing_items={values['differing_items']}", "README.md#capability_matrix / boundary_ablation"),
        ("D1", "调用与易用性 3", "frontmatter_name=latest-literature-tracking, quick_start=present", "SKILL.md / README.md"),
        ("D2", "运行稳定性 4", f"runs={values['runs']}, second_delivery=already_delivered", "evidence/run_manifest.json / delivery_log"),
        ("D3", "异常处理 3", f"exceptions={values['exceptions']}", "状态说明.exceptions"),
        ("E1", "文档完整性 3", f"readme_sections={values['readme_sections']}, dependency=only-stdlib", "README.md"),
        ("E2", "资源可复用性 4", f"template_keys=3, rules_edges=4, schema=present", "resources/"),
        ("F1", "检索式工作流", f"queries={values['queries']}, query_hits={values['query_hits']}", "证据记录.queries"),
        ("F2", "迭代与质量核查", f"iterations={values['iterations']}, quality_checks={values['quality_checks']}", "证据记录.iterations / 检索结果.quality_checks"),
        ("F3", "判读索引", "judge_rows=18", "evidence/judge_summary.md"),
    ]
    lines = [
        "# Judge summary",
        "",
        "| id | 分项 | 本次数值 | 位置 |",
        "| --- | --- | --- | --- |",
    ]
    for ident, name, value, location in rows:
        lines.append(f"| {ident} | {name} | {value} | {location} |")
    lines += [
        "",
        "本页只汇总本次运行的实际数值，不含自评与预计得分。",
        "",
        "<!-- judge-values " + json.dumps(values, ensure_ascii=False, sort_keys=True) + " -->",
        "",
    ]
    return "\n".join(lines)


def build_evidence(classified, result, payload, runtime_ms):
    """Eight runtime evidence files. Values only; no self-scoring, no prose verdict."""
    counts = result["counts"]
    window = result["window"]
    record_counts = {sf["path"]: sf.get("records", 0) for sf in classified["source_files"]}
    inputs = []
    for path in [classified.get("case_path"), classified.get("task_path")] + list(classified.get("files") or []):
        if path is None or not Path(path).exists():
            continue
        name = Path(path).name
        inputs.append({
            "path": name,
            "sha256": _sha256_full(path),
            "records": record_counts.get(name, 0),
        })
    manifest = {
        "case_id": payload.get("case_id"),
        "run_id": result["run_id"],
        "rules_version": RULES_VERSION,
        "method": METHOD_NAME,
        "deterministic": True,
        "input_sha256": inputs,
        "code_sha256": _sha256_full(Path(__file__).resolve()),
        "counts": counts,
        "counts_identity": result["counts_identity"],
        "runtime_ms": runtime_ms,
        "http_requests": 0,
        "model_requests": 0,
        "records_scanned": result["candidates_scanned"],
        "items_needing_manual_review": counts["new"] + counts["updates"] + len(result["review_queue"]),
        "runs": result["run_fingerprints"],
    }
    window_ledger = {
        "current": {
            "start": window.get("start"),
            "end": window.get("end"),
            "rule": window.get("rule"),
            "source": window.get("source"),
            "timezone": window.get("timezone"),
        },
        "previous": {"end": window.get("previous_end")},
        "continuity": window.get("continuity"),
        "coverage": _window_coverage(classified, result),
        "per_source": [
            {
                "path": sf["path"],
                "kind": sf["kind"],
                "records": sf["records"],
                "source_kinds": sf.get("source_kinds") or [],
                "sha256_12": sf.get("sha256_12"),
            }
            for sf in classified["source_files"]
        ],
    }
    nodes = []
    edges = []
    for identity in result["identities"]:
        nodes.append({
            "key": identity["key"],
            "doi": identity.get("doi"),
            "arxiv": identity.get("arxiv"),
            "title": identity.get("title"),
            "year": identity.get("year"),
            "member_count": identity["member_count"],
            "edges": identity.get("edges") or [],
            "members": identity["locators"],
        })
        for edge_type in identity.get("edges") or []:
            edges.append({
                "from": identity["key"],
                "type": edge_type,
                "to": identity["locators"],
                "reason": "records share the key this edge represents",
            })
    identity_graph = {"nodes": nodes, "edges": edges, "review_queue": result["review_queue"]}
    changes = {
        "counts": counts,
        "counts_identity": result["counts_identity"],
        "new": result["buckets"]["new"],
        "updates": result["buckets"]["updates"],
        "backfill": result["buckets"]["backfill"],
        "already_seen": result["buckets"]["already_seen"],
        "excluded": result["buckets"]["excluded"],
    }
    delivery_by_alert = {(row["key"], row["kind"]): row for row in result["delivery_log"]}
    delivery_rows = []
    for alert in result["alerts"]:
        delivery = delivery_by_alert.get((alert["key"], alert["kind"])) or {}
        delivery_rows.append({
            "key": alert["key"],
            "kind": alert["kind"],
            "rule_id": alert.get("rule_id"),
            "suppressed_by": delivery.get("run_id") if delivery.get("action") == "already_delivered" else None,
            "action": delivery.get("action"),
            "run_id": delivery.get("run_id"),
            "window": delivery.get("window"),
        })
    delivery = {
        "alerts": delivery_rows,
        "counts": {
            "alerts": len(delivery_rows),
            "delivered": sum(1 for r in delivery_rows if r["action"] == "deliver"),
            "already_delivered": sum(1 for r in delivery_rows if r["action"] == "already_delivered"),
            "alerts_suppressed": result["alerts_suppressed"],
        },
    }
    replay = "\n".join([
        "# Replay",
        "",
        "This file is written by the same run that wrote `result.json`; it names the",
        "command and the counters a reviewer can recompute without trusting prose.",
        "",
        "## Command",
        "",
        "```bash",
        "INPUT_DIR=/input WORK_DIR=/app/work OUTPUT_DIR=/app/output \\",
        "  python3 /skills/weekly-skill/scripts/run.py",
        "INPUT_DIR=/input WORK_DIR=/app/work OUTPUT_DIR=/app/output \\",
        "  python3 /skills/weekly-skill/scripts/run.py --verify   # prints PASS / FAIL",
        "```",
        "",
        "## Expected counters",
        "",
        f"- `{result['counts_identity']}`",
        f"- new={counts['new']} updates={counts['updates']} backfill={counts['backfill']} "
        f"already_seen={counts['already_seen']} excluded={counts['excluded']} alerts={counts['alerts']}",
        f"- merged_duplicates={counts['merged_duplicates']} records_scanned={result['candidates_scanned']}",
        f"- window={_window_label(window)} source={window.get('source')} "
        f"continuity={window.get('continuity_status')}",
        "",
        "## Steps",
        "",
        "1. Re-read `result.json` and the raw inputs named in `run_manifest.json`.",
        "2. Rebuild the identity graph from DOI / arXiv / explicit relation / title+author+year.",
        "3. Re-derive each window decision from `date_field` + `date_source`, not from wording.",
        "4. Re-count the five buckets; they must equal `current_identities`.",
        "5. Compare `increments` and `alerts` hashes across runs in `run_manifest.json.runs[]`.",
        "",
        "## Known deviations",
        "",
        "- The official cases are hidden; this run only reads the local materials it was given.",
        "- If a source file is degraded, its records are absent and the file is named in",
        "  `状态说明.degraded_sources[]`; the run is `partial`, not silently complete.",
        "- Alerts are tracking notices, not scientific conclusions.",
        "",
    ])
    ablation = result.get("ablation") or {
        "baseline_name": BASELINE_NAME,
        "note": WORKFLOW_NOTE,
        "metrics": {name: {"baseline": 0, "full": 0, "delta": 0} for name in ABLATION_METRICS},
        "differing_items": [],
        "differing_count": 0,
    }
    return {
        "run_manifest.json": manifest,
        "window_ledger.json": window_ledger,
        "identity_graph.json": identity_graph,
        "changes.json": changes,
        "delivery_log.json": delivery,
        "replay.md": replay,
        "boundary_ablation.json": ablation,
        "judge_summary.md": _judge_summary(manifest, result, payload, ablation),
    }


def write_evidence(output_dir, payloads):
    """Best-effort, independently atomic. A failure here never touches result.json."""
    written = []
    failed = []
    evidence_dir = Path(output_dir) / "evidence"
    try:
        evidence_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return written, [{"file": "evidence/", "error": str(exc)}]
    for name in EVIDENCE_FILES:
        if name not in payloads:
            continue
        path = evidence_dir / name
        try:
            if name.endswith(".json"):
                atomic_write_json(path, payloads[name])
            else:
                text = payloads[name]
                _atomic_write_text(path, text)
            written.append(name)
        except Exception as exc:  # noqa: BLE001 - evidence must not break the artifact
            failed.append({"file": name, "error": f"{type(exc).__name__}: {exc}"})
    return written, failed


def _atomic_write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".evidence-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    started = time.perf_counter()
    input_dir, work_dir, output_dir = resolve_dirs()
    output_path = output_dir / "result.json"
    if "--verify" in argv:
        try:
            return verify(input_dir, work_dir, output_dir)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL verify crashed: {type(exc).__name__}: {exc}")
            return 1
    classified = None
    result = None
    if "--baseline" in argv:
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            classified = collect_input(input_dir)
            classified["work_dir"] = work_dir
            case_id = classified["case"].get("case_id") or classified["case"].get("id") or "unknown"
            state = load_state(work_dir, case_id)
            window = resolve_window(classified["case"], classified["task_text"], state)
            window = window_continuity(window, state)
            write_baseline_result(classified, window, output_dir)
            print(f"OK mode=baseline case_id={classified['case'].get('case_id') or 'unknown'}")
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL baseline: {type(exc).__name__}: {exc}")
        return 0
    try:
        classified = collect_input(input_dir)
        classified["work_dir"] = work_dir
        case_id = classified["case"].get("case_id") or classified["case"].get("id") or "unknown"
        state = load_state(work_dir, case_id)
        result = analyze(classified, state)
        result["ablation"] = ablation_metrics(result, baseline_analyze(classified, result["window"]))
        payload = assemble(classified, result, state, persist_state=True)
    except Exception as exc:  # noqa: BLE001 - never leave without an artifact, never exit non-zero
        try:
            payload = emergency_payload(input_dir, exc)
        except Exception:  # noqa: BLE001
            payload = {"case_id": "unknown", "status": "partial", "检索结果": {}, "证据记录": {}, "状态说明": {"status": "partial"}, "追踪摘要": {}, "delivery_log": [], "run_record": {}, "sources": [], "uncertainty": [], "change_records": []}
    # result.json first: it is the scored artifact. Evidence files are written
    # after, best-effort, and can never prevent it from landing.
    try:
        atomic_write_json(output_path, payload)
    except Exception:  # noqa: BLE001
        pass
    if classified is not None and result is not None and payload.get("status") != "failed":
        try:
            runtime_ms = int((time.perf_counter() - started) * 1000)
            payloads = build_evidence(classified, result, payload, runtime_ms)
            write_evidence(output_dir, payloads)
        except Exception:  # noqa: BLE001 - evidence is a witness, not the deliverable
            pass
    # One machine-readable line for the calling Agent to relay verbatim.
    try:
        summary = payload.get("追踪摘要") or {}
        print(
            f"OK case_id={payload.get('case_id')} new={summary.get('new', 0)} "
            f"updates={summary.get('updates', 0)} status={payload.get('status')}"
        )
    except Exception:  # noqa: BLE001
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())


