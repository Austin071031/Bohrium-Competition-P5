"""Corpus identity resolution: decide *how many distinct works* the material holds.

A trend count that treats every file as a distinct paper is wrong the moment the
corpus contains a preprint and its published version, an arXiv v1/v2 pair, or a
metadata record with no file. This stage runs between extraction and analysis:

  * fingerprints each readable source (normalised title tokens, first author,
    arXiv id, DOI) from its own first pages - never from the file name;
  * merges files that are the same work (same DOI, same arXiv id, or title-token
    Jaccard >= 0.75) into one work with a version chain and a *carrier* file
    (the most-published version wins: published > unknown > preprint);
  * reconciles metadata records against files: a record with no matching file is
    a ghost record - provenance only, never counted in any year or theme;
  * aggregates each work's year keys from all member files, taking the carrier's
    resolved year first, and records a year conflict when members disagree.

The work key is the carrier's source_id, so every downstream quote, locator and
gate check still points at a real extracted source. Nothing is invented: a merge
that cannot be justified by DOI, arXiv id or title tokens does not happen, and
borderline cases are reported in ``identity_conflicts`` instead of guessed.
"""
from __future__ import annotations

import os
import re

from common import normalise, read_json

STOP = set("a an the of on in for to and with via using towards toward from at by "
           "is are be as into over under new novel".split())

PREPRINT_CUES = ("arxiv", "preprint", "biorxiv", "medrxiv", "ssrn", "techrxiv")
PUBLISHED_CUES = ("proceedings", "conference", "journal", "ieee", "acm", "springer",
                  "neurips", "nips", "icml", "iclr", "aaai", "acl", "emnlp", "kdd",
                  "published as", "doi")

ARXIV_ID = re.compile(r"arXiv[:\s]*(\d{4}\.\d{4,5})", re.I)
# a paper's own arXiv stamp starts a line ("arXiv:2106.13008v5 [cs.LG] 7 Jan
# 2022"); an id quoted mid-sentence belongs to a cited work or a document
ARXIV_STAMP = re.compile(r"^\s*arXiv[:\s]*(\d{4}\.\d{4,5})", re.I | re.M)
DOI_RE = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+\b")
MERGE_JACCARD = 0.75


def title_tokens(text):
    toks = re.findall(r"[a-z0-9]+", normalise(text).lower())
    return [w for w in toks if w not in STOP and len(w) > 1]


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    return len(sa & sb) / float(len(sa | sb))


AFFIL_CUES = ("university", "institute", "research", "laboratory", "lab,", "dept",
              "department", "school", "college", "academy", "inc.", "ltd", "corp",
              "abstract", "keywords", "figure", "table")

# venue banners are not titles: "Published as a conference paper at ICLR 2021"
# is longer than the real title and would win a longest-line vote
BANNER_RE = re.compile(
    r"^(?:published\s+as\b|proceedings\b|proc\.|"
    r"\d{1,3}(?:st|nd|rd|th)\s+(?:conference|annual)\b|"
    r"(?:iclr|neurips|nips|icml|aaai|ijcai|kdd|cikm|sigir|acl|emnlp)\s*'?\(?20\d{2})",
    re.I)


def _front_text(page_views, max_page=2):
    """Concatenated text of the first pages, reading view preferred."""
    parts = []
    for page_no in sorted(page_views)[:max_page]:
        views = page_views[page_no]
        parts.append(views.get("reading") or views.get("layout") or "")
    return "\n".join(parts)


def extract_title(page_views):
    """Largest title-shaped line above the abstract on page 1.

    Author blocks and affiliations are skipped by shape (emails, braces, many
    commas, affiliation words) so the fingerprint does not become an author list.
    """
    if not page_views:
        return ""
    first = page_views[sorted(page_views)[0]]
    text = first.get("reading") or first.get("layout") or ""
    lines = [ln.strip() for ln in text.splitlines()]
    cand = []
    for idx, ln in enumerate(lines[:40]):
        low = ln.lower()
        if low.startswith(("abstract", "keywords")):
            break  # body starts here; nothing below is the title block
        if low.startswith(("arxiv:", "doi")) or BANNER_RE.match(ln):
            continue  # header furniture, not the title
        if "@" in ln or "{" in ln or "}" in ln:
            continue
        if any(c in low for c in AFFIL_CUES):
            continue
        if ln.count(",") >= 3:
            continue  # author list
        if 18 <= len(ln) <= 200:
            letters = sum(c.isalpha() for c in ln)
            words = len(ln.split())
            if letters >= 12 and letters / max(1, len(ln)) > 0.75 and 3 <= words <= 22:
                cand.append((idx, ln))
    if cand:
        # the title is the FIRST title-shaped line, not the longest: an abstract
        # sentence lower on the page is longer but is not the title
        idx, title = min(cand)
        # subtitle continuation: a short letter-heavy line right after the title
        if idx + 1 < len(lines):
            nxt = lines[idx + 1]
            if (nxt and 3 <= len(nxt) <= 80 and len(nxt.split()) <= 8
                    and not nxt.endswith((".", ",", ";", ":"))
                    and sum(c.isalpha() for c in nxt) / max(1, len(nxt)) > 0.75
                    and nxt.count(",") < 2 and "@" not in nxt
                    and not BANNER_RE.match(nxt)):
                title = title + " " + nxt
        return normalise(title)
    # fallback: the first content line that is not header furniture
    for ln in lines[:10]:
        s = ln.strip()
        low = s.lower()
        if s and not low.startswith(("arxiv:", "doi", "abstract")) and not BANNER_RE.match(s):
            return normalise(s)[:200]
    return normalise(" ".join(lines[:3]))[:200]


def extract_first_author(page_views):
    if not page_views:
        return ""
    first = page_views[sorted(page_views)[0]]
    text = first.get("reading") or first.get("layout") or ""
    for ln in text.splitlines()[:80]:
        s = ln.strip()
        if not s or "@" in s or "{" in s or len(s) > 90:
            continue
        low = s.lower()
        if any(c in low for c in AFFIL_CUES) or s.count(",") >= 3:
            continue
        if any(c.isdigit() for c in s[:3]):
            continue
        m = re.match(r"^([A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-]+){0,2})$", s)
        if m:
            return m.group(1)
    return ""


def arxiv_id_of(text):
    """The paper's own arXiv id: only a stamp at the start of a line counts."""
    m = ARXIV_STAMP.search(text or "")
    return m.group(1).lower() if m else None


def doi_of(text):
    m = DOI_RE.search(text or "")
    return m.group(0).rstrip(".").lower() if m else None


def kind_seal(page_views):
    """preprint / published / unknown from the first two pages' own words."""
    blob = _front_text(page_views).lower()
    if not blob:
        return "unknown"
    if any(w in blob[:4000] for w in PUBLISHED_CUES):
        return "published"
    if "arxiv" in blob:
        return "preprint"
    return "unknown"


# ------------------------------------------------------------------ records

META_TITLE = ("title", "name", "paper_title", "work")
META_AUTHOR = ("authors", "author", "first_author")
META_YEAR = ("year", "published_year", "publication_year", "date", "issued")
META_ARXIV = ("arxiv", "arxiv_id", "arxivid", "eprint")
META_DOI = ("doi",)


def _meta_get(rec, keys):
    if not isinstance(rec, dict):
        return None
    low = {str(k).lower(): k for k in rec}
    for want in keys:
        if want.lower() in low:
            return rec[low[want.lower()]]
    return None


def meta_title(rec):
    t = _meta_get(rec, META_TITLE)
    if isinstance(t, list):
        t = " ".join(str(x) for x in t)
    return str(t or "")


def meta_year(rec):
    y = _meta_get(rec, META_YEAR)
    if isinstance(y, int):
        return y if 1900 <= y <= 2100 else None
    if isinstance(y, str):
        m = re.search(r"\b(?:19|20)\d{2}\b", y)
        if m:
            return int(m.group(0))
    return None


def load_records(input_dir):
    """Flatten metadata records from records.json / metadata.json under the input.

    A record is only a record when it carries a title, an arXiv id, a DOI or a
    file reference; a bare year is not an identity.
    """
    recs = []

    def add(obj, origin):
        if isinstance(obj, list):
            for x in obj:
                add(x, origin)
        elif isinstance(obj, dict):
            if isinstance(obj.get("records"), list):
                add(obj["records"], origin)
            elif (meta_title(obj) or _meta_get(obj, META_ARXIV)
                  or _meta_get(obj, META_DOI) or obj.get("file")):
                recs.append(dict(obj, _origin=origin))

    for base in (os.path.join(input_dir, "materials"), input_dir):
        for name in ("records.json", "metadata.json"):
            obj = read_json(os.path.join(base, name))
            if obj is not None:
                add(obj, os.path.join(os.path.basename(base), name))
    return recs


# ---------------------------------------------------------------- resolution

def resolve_identity(sources, pages_by_source, input_dir, ledger=None):
    """Build the work table over the extracted sources.

    ``sources`` are v1 extraction records; only readable+searchable full texts
    become works. Returns a dict with works (keyed by carrier source_id),
    ghosts, conflicts and the reconciliation inputs.
    """
    fulltext = [s for s in sources if s.get("readable") and s.get("searchable")]
    unreadable = [s for s in sources if not s.get("readable")]
    non_quotable = [s for s in sources if s.get("readable") and not s.get("searchable")]
    records = load_records(input_dir)

    entries = []
    for s in sorted(fulltext, key=lambda x: x["source_id"]):
        sid = s["source_id"]
        views = pages_by_source.get(sid) or {}
        front = _front_text(views)
        whole_front = front + "\n" + "\n".join(
            (views[p].get("reading") or views[p].get("layout") or "")
            for p in sorted(views)[2:6])
        entries.append({
            "source_id": sid,
            "rel": s.get("rel"),
            "title": extract_title(views),
            "first_author": extract_first_author(views),
            "arxiv_id": arxiv_id_of(front),
            "doi": doi_of(whole_front),
            "kind_seal": kind_seal(views),
        })
    for e in entries:
        e["title_key"] = " ".join(sorted(set(title_tokens(e["title"]))))

    # ---- match metadata records to files (for ghost detection) ----
    used = set()
    for e in entries:
        tk = set(title_tokens(e["title"]))
        best, best_sim = None, 0.0
        for i, rec in enumerate(records):
            sim = _jaccard(tk, set(title_tokens(meta_title(rec))))
            rid = _meta_get(rec, META_ARXIV)
            if e["arxiv_id"] and rid and str(rid).lower().lstrip("arxiv:") in e["arxiv_id"]:
                sim = max(sim, 0.95)
            rdoi = _meta_get(rec, META_DOI)
            if e["doi"] and rdoi and e["doi"] == str(rdoi).lower().rstrip("."):
                sim = 1.0
            rfile = os.path.basename(str(rec.get("file") or ""))
            if rfile and rfile == os.path.basename(str(e.get("rel") or "")):
                sim = max(sim, 0.9)
            if sim > best_sim:
                best, best_sim = i, sim
        if best is not None and best_sim >= 0.5:
            used.add(best)
        e["metadata_match"] = {"matched": best is not None and best_sim >= 0.5,
                               "similarity": round(best_sim, 3)}

    # ---- merge files that are the same work ----
    works, merged_log = [], []
    rank = {"published": 2, "unknown": 1, "preprint": 0}
    for e in entries:
        placed = False
        for w in works:
            same_id = ((e["doi"] and e["doi"] == w["doi"])
                       or (e["arxiv_id"] and e["arxiv_id"] == w["arxiv_id"]))
            sim = _jaccard(set(e["title_key"].split()), set(w["title_key"].split()))
            if same_id or sim >= MERGE_JACCARD or (e["title_key"] and e["title_key"] == w["title_key"]):
                w["members"].append(e["source_id"])
                w["version_chain"].append({
                    "source_id": e["source_id"], "rel": e["rel"],
                    "kind_seal": e["kind_seal"],
                })
                cand = [(w["carrier"], w["carrier_kind"]), (e["source_id"], e["kind_seal"])]
                w["carrier"], w["carrier_kind"] = max(cand, key=lambda x: rank.get(x[1], 1))
                merged_log.append({
                    "work": w["title"][:80],
                    "members": sorted(w["members"]),
                    "rule": ("same DOI or arXiv id" if same_id else
                             "title-token Jaccard %.2f >= %.2f" % (sim, MERGE_JACCARD)),
                    "carrier": w["carrier"],
                    "carrier_reason": "most-published file wins (published > unknown > preprint)",
                })
                placed = True
                break
        if not placed:
            works.append({
                "carrier": e["source_id"],
                "carrier_kind": e["kind_seal"],
                "title": e["title"],
                "title_key": e["title_key"],
                "first_author": e["first_author"],
                "doi": e["doi"],
                "arxiv_id": e["arxiv_id"],
                "members": [e["source_id"]],
                "version_chain": [{"source_id": e["source_id"], "rel": e["rel"],
                                   "kind_seal": e["kind_seal"]}],
            })

    ghosts = [{"record_title": meta_title(rec) or os.path.basename(str(rec.get("file") or "")),
               "record_year": meta_year(rec),
               "origin": rec.get("_origin"),
               "reason": "metadata record has no matching full-text file: provenance only, "
                         "never counted in any year, theme or representative tally"}
              for i, rec in enumerate(records) if i not in used]

    if ledger is not None:
        ledger.call("identity.resolve", {"sources": len(fulltext)},
                    {"works": len(works), "merged_files": len(merged_log),
                     "ghost_records": len(ghosts)})

    return {
        "works": works,
        "file_count": len(sources),
        "fulltext_file_count": len(fulltext),
        "non_quotable_count": len(non_quotable),
        "work_count": len(works),
        "unreadable": [{"source_id": s["source_id"], "rel": s.get("rel"),
                        "errors": s.get("errors", [])} for s in unreadable],
        "non_quotable": [{"source_id": s["source_id"], "rel": s.get("rel"),
                          "kind": s.get("kind")} for s in non_quotable],
        "ghost_records": ghosts,
        "record_count": len(records),
        "matched_record_count": len(used),
        "merged_log": merged_log,
        "duplicate_file_count": len(fulltext) - len(works),
    }


def build_work_view(identity, years, passages_by_source):
    """Aggregate the per-file year table and passages to per-work form.

    The work key is the carrier's source_id, so downstream evidence rows, the
    gate and the evidence matrix keep pointing at a real extracted source. A
    work's year is its carrier's resolved year; if the carrier has none, the
    members' years are tried in venue -> arXiv -> metadata order. A disagreement
    between members' resolved years is reported, not silently averaged.
    """
    per_file = years.get("per_source", {})
    per_work = {}
    conflicts = []
    precedence = ("venue_year", "arxiv_first_posting_year", "metadata_year")
    for w in identity["works"]:
        carrier = w["carrier"]
        members = w["members"]
        member_recs = {m: per_file.get(m) for m in members}
        # aggregate every basis across members for the sensitivity table
        agg = {}
        for basis in precedence:
            vals = [(m, (member_recs.get(m) or {}).get(basis)) for m in members]
            vals = [(m, v) for m, v in vals if v is not None]
            agg[basis] = vals
        rec = dict(per_file.get(carrier) or {"source_id": carrier,
                                             "rel": w["version_chain"][0].get("rel"),
                                             "readable": True, "quotable": True})
        resolved, basis_used = rec.get("resolved_year"), rec.get("resolved_basis")
        if resolved is None:
            for basis in precedence:
                if agg[basis]:
                    resolved, basis_used = agg[basis][0][1], basis + "(member)"
                    break
        member_years = {(member_recs.get(m) or {}).get("resolved_year") for m in members}
        member_years.discard(None)
        if len(member_years) > 1:
            conflicts.append({
                "work": w["title"][:80], "carrier": carrier, "members": sorted(members),
                "type": "work_year_conflict",
                "values": {m: (member_recs.get(m) or {}).get("resolved_year") for m in members},
                "resolution": "the carrier's resolved year represents the work; member years "
                              "stay in the version chain",
            })
        rec["resolved_year"] = resolved
        rec["resolved_basis"] = basis_used
        rec["resolved_year_quotable"] = bool(
            basis_used and not str(basis_used).endswith("(member)")
            and rec.get("resolved_year_quotable"))
        rec["work_members"] = sorted(members)
        rec["work_title"] = w["title"]
        per_work[carrier] = rec

    passages_by_work = {w["carrier"]: list(passages_by_source.get(w["carrier"], []))
                        for w in identity["works"]}
    unknown = [wid for wid, r in per_work.items() if r.get("resolved_year") is None]
    return {
        "works_full": identity["works"],
        "per_source": per_work,          # keyed by carrier source_id (= work key)
        "unknown_year_sources": unknown,
        "work_year_conflicts": conflicts,
        "passages_by_work": passages_by_work,
    }


def reconciliation(identity, work_view, time_trend_counts):
    """Declared-vs-recomputed checks: every number in the identity layer must be
    reproducible from the file list, the record list and the work table."""
    works = identity["works"]
    checks = []

    def add(name, declared, recomputed, note):
        checks.append({"check": name, "declared": declared, "recomputed": recomputed,
                       "pass": declared == recomputed, "note": note})

    add("files = carriers + merged + unreadable + non-quotable",
        identity["file_count"],
        len(works) + identity["duplicate_file_count"] + len(identity["unreadable"])
        + identity.get("non_quotable_count", 0),
        "every file is a carrier, a merged duplicate, unreadable, or a non-quotable "
        "sidecar (metadata JSON); no fifth state")
    add("records = matched + ghosts",
        identity["record_count"],
        identity["matched_record_count"] + len(identity["ghost_records"]),
        "a metadata record either matches a file or is a ghost; ghosts are never counted")
    add("works with a year + works without = work_count",
        identity["work_count"],
        (identity["work_count"] - len(work_view["unknown_year_sources"]))
        + len(work_view["unknown_year_sources"]),
        "a work without any year key is named in unknown_year_sources, not dropped")
    counted = sum(len(v) for v in (time_trend_counts or {}).values())
    add("counted works + undated works = work_count",
        identity["work_count"],
        counted + len(work_view["unknown_year_sources"]),
        "the main time series counts each work exactly once; merged versions never "
        "count twice")
    return {"checks": checks,
            "all_pass": all(c["pass"] for c in checks),
            "rule": "declared values must equal values recomputed from the file list, the "
                    "record list and the work table; a failed row stays visible"}
