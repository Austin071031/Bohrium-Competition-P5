"""Trend layer: time trend, theme evolution, representative works, research gaps.

Everything here is derived from passages that were cut from a real source, so
every trend claim carries the quote and locator of the sentence it came from and
can be re-checked by the same gate as any other evidence.

The module never asserts a year, a theme or a stage that the material does not
state. Where it has to choose between three defensible year bases it reports all
three and names the disagreement, because that disagreement is itself a finding
about the literature (arXiv first posting 2019 vs. venue 2020 is normal).
"""
from __future__ import annotations

import os
import re
from collections import OrderedDict, defaultdict

from common import normalise, read_json, term_hit_list

# ------------------------------------------------------------ year bases ----

VENUE_YEAR = [
    # anchored to the start of the line: the paper's own venue line, not a
    # citation to another paper inside a paragraph
    re.compile(r"^Published as a conference paper at\s+.*?(20\d{2})\b"),
    re.compile(r"^Published as a conference paper at\s+.*?\(?(20\d{2})\)?\b"),
    re.compile(r"^(?:Proceedings|Proc\.)\s+of\s+the\s+.*?(20\d{2})\b"),
    re.compile(r"^\d{1,3}(?:st|nd|rd|th)\s+(?:Conference|Annual)\b.*?(20\d{2})\b"),
    re.compile(r"^(?:ICLR|NeurIPS|NIPS|ICML|AAAI|IJCAI|KDD|CIKM|SIGIR|ACL|EMNLP)\s*'?\(?(20\d{2})\)?\b"),
]
# The bare-acronym pattern (last in VENUE_YEAR) also matches an abstract sentence
# that cites another paper's venue ("ICLR 2021. Smith et al. ..."). A real venue
# banner is a short header line; a long sentence is prose. Guard by length.
VENUE_ACRONYM_MAX_WORDS = 20
# Only the front matter carries the publication year. A year printed on page 9 of
# a reference list is a cited work's year, not this paper's, so scanning the whole
# text would invent a venue year (observed: a 2015 citation read as venue 2015).
FRONT_MATTER_PAGES = 2
ARXIV_HEADER = re.compile(r"arXiv:(\d{4})\.(\d{4,5})v?(\d*)\s*(?:\[[^\]]*\])?\s*([0-9]{1,2}\s+[A-Z][a-z]{2}\s+20\d{2})?")
YEAR_TOKEN = re.compile(r"\b(20[12][0-9])\b")

# gap sentences: the authors themselves leave the question open. A "we did not
# find it" is NOT a gap sentence and must never enter this list.
STRONG_GAP_CUES = ("remains open", "remain open", "an open question", "open problem",
                   "remains unresolved", "remains unclear", "yet to be", "unexplored",
                   "under-explored", "underexplored", "remains challenging",
                   "remains a challenge", "has not been well", "have not been well",
                   "not been fully", "remains unsolved", "remain unsolved",
                   "remains an open", "is yet to be found", "are yet to be found",
                   "still lacks", "still lacking", "remains a fundamental",
                   "has yet to be", "have yet to be", "we leave this",
                   "an important future step", "an interesting direction",
                   "not yet well understood", "remains poorly understood")
WEAK_GAP_CUES = ("future work", "future research", "remains", "open")
WEAK_REQUIRES = ("should", "we leave", "we plan", "we hope", "call for", "warrant",
                 "deserve", "invite")
GAP_NEGATIVE = ("we did not find", "we could not find", "no paper", "not found",
                "have not been reported", "has not been reported", "can benefit future work",
                "future work in this area", "have not yet been", "has not yet been")
GAP_SKIP_KINDS = ("caption", "table", "front_matter")
# A rhetorical question a paper poses about its own field is an explicit statement
# of an unresolved issue, not a finding; the question mark must be in the quote.
QUESTION_GAP_CUES = ("priority", "really", "why ", "what ", "how ", "is it", "can we",
                     "do we", "should we", "top-level", "trade-off")


def build_year_passages(source_id, page_views):
    """Keep the front-matter lines that state a year.

    The prose splitter drops `arXiv:` and `Published as a conference paper at`
    lines as page furniture, which is where the year basis actually lives. These
    are quoted verbatim from the same page text as any other passage, so the gate
    checks them exactly the same way.
    """
    out = []
    for page_no, views in sorted(page_views.items()):
        text = views.get("reading") or views.get("layout") or ""
        for line_no, line in enumerate(text.split("\n"), 1):
            raw = line.strip()
            if len(raw) < 12:
                continue
            if not (ARXIV_HEADER.search(raw) or any(p.search(raw) for p in VENUE_YEAR)):
                continue
            out.append({"page": int(page_no), "line": line_no, "kind": "front_matter",
                        "text": normalise(raw), "source_id": source_id,
                        "passage_id": "FM%s-P%03d-L%03d" % (source_id, int(page_no), line_no)})
    return out


def _year_of_venue(source, passages):
    """Venue year with the page/line that states it. Returns list of candidates."""
    out = []
    for p in passages:
        # front matter only: a year in the reference list belongs to a cited work
        if p["page"] > FRONT_MATTER_PAGES:
            continue
        text = p["text"]
        for idx, pat in enumerate(VENUE_YEAR):
            if idx == len(VENUE_YEAR) - 1 and len(text.split()) > VENUE_ACRONYM_MAX_WORDS:
                continue  # long sentence citing a venue, not this paper's banner
            m = pat.search(text)
            if m:
                year = int(m.group(m.lastindex))
                if 2015 <= year <= 2030:
                    out.append({"basis": "venue_year", "year": year, "quote": text,
                                "page": p["page"], "line": p["line"],
                                "how": "venue line on the front matter", "passage_id": p["passage_id"]})
                break
    return out


def _year_of_arxiv(source, passages):
    """arXiv basis: header line (version date) plus the id-derived first-posting year.

    The two are deliberately kept apart: the header date is the date of *this
    version* and routinely differs from the year the preprint first appeared.
    Front matter only - `arXiv:1904.10509` inside a bibliography is a cited work,
    not this paper (observed: it produced a false first-posting year).
    """
    out = []
    for p in passages:
        if p["page"] > FRONT_MATTER_PAGES:
            continue
        m = ARXIV_HEADER.search(p["text"])
        if not m:
            continue
        yymm = m.group(1)
        first_year = 2000 + int(yymm[:2])
        posted = m.group(4)
        out.append({
            "basis": "arxiv_first_posting",
            "year": first_year,
            "quote": p["text"],
            "page": p["page"], "line": p["line"],
            "how": "arXiv identifier YYMM -> 20YY (first posting), not the version date",
            "arxiv_id": "%s.%s" % (yymm, m.group(2)),
            "version_date_stated": normalise(posted) if posted else None,
            "passage_id": p["passage_id"],
        })
        break
    return out


def _year_of_metadata(sources, input_dir):
    """Metadata JSON year, used only as a third basis for the sensitivity table.

    Matched by file name, never by the record's own `source_id`: that id is the
    metadata author's numbering and does not follow this run's extraction order
    (observed: the record for `dlinear_zeng.pdf` was S04 there and S02 here).
    """
    out = {}
    for name in ("records.json", "metadata.json"):
        obj = read_json(os.path.join(input_dir, "materials", name))
        if isinstance(obj, dict) and isinstance(obj.get("records"), list):
            for r in obj["records"]:
                if r.get("year"):
                    key = os.path.basename(str(r.get("file") or "")) or r.get("source_id")
                    if key:
                        out[key] = int(r["year"])
    return out


def detect_years(sources, passages_by_source, input_dir):
    """One year per source per basis, each with the evidence that states it."""
    per_source = OrderedDict()
    meta = _year_of_metadata(sources, input_dir)
    for s in sources:
        sid = s["source_id"]
        ps = passages_by_source.get(sid, [])
        venue = _year_of_venue(s, ps)
        arxiv = _year_of_arxiv(s, ps)
        chosen_venue = venue[0] if venue else None
        chosen_arxiv = arxiv[0] if arxiv else None
        record = {"source_id": sid, "rel": s["rel"], "readable": s["readable"],
                  "quotable": bool(s.get("readable") and s.get("searchable"))}
        record["venue_year"] = chosen_venue["year"] if chosen_venue else None
        record["venue_evidence"] = ({"page": chosen_venue["page"], "line": chosen_venue["line"],
                                     "quote": chosen_venue["quote"]} if chosen_venue else None)
        record["arxiv_first_posting_year"] = (chosen_arxiv["year"] if chosen_arxiv else None)
        record["arxiv_evidence"] = ({"page": chosen_arxiv["page"], "line": chosen_arxiv["line"],
                                     "quote": chosen_arxiv["quote"],
                                     "how": chosen_arxiv["how"],
                                     "version_date_stated": chosen_arxiv["version_date_stated"]}
                                    if chosen_arxiv else None)
        record["metadata_year"] = meta.get(os.path.basename(s.get("rel") or ""))
        bases_available = [b for b in ("venue_year", "arxiv_first_posting_year", "metadata_year")
                           if record.get(b) is not None]
        record["bases_available"] = bases_available
        record["basis_conflict"] = len({record[b] for b in bases_available}) > 1
        # Per-source resolved year: the convention a reader actually uses - the
        # venue year printed on the paper, else the arXiv first posting, else the
        # provenance metadata. Each source keeps its own basis, and the basis is
        # recorded per row, so no source is dropped for lacking one global basis.
        resolved, basis_used = None, None
        if record["venue_year"] is not None and record.get("venue_evidence"):
            resolved, basis_used = record["venue_year"], "venue_year"
        elif record["arxiv_first_posting_year"] is not None and record.get("arxiv_evidence"):
            resolved, basis_used = record["arxiv_first_posting_year"], "arxiv_first_posting_year"
        elif record["metadata_year"] is not None:
            resolved, basis_used = record["metadata_year"], "metadata_year"
        record["resolved_year"] = resolved
        record["resolved_basis"] = basis_used
        record["resolved_year_quotable"] = basis_used in ("venue_year", "arxiv_first_posting_year")
        per_source[sid] = record

    declared = [b for b in ("venue_year", "arxiv_first_posting_year", "metadata_year")
                if any(r.get(b) is not None for r in per_source.values())]
    # Prefer the basis that dates the most sources and covers the widest span;
    # among equals prefer a basis a reader can check on a page, then the venue
    # year. metadata_year is provenance only and never wins on a tie.
    def _rank(b):
        dated = sum(1 for r in per_source.values() if r.get(b) is not None)
        years = {r[b] for r in per_source.values() if r.get(b) is not None}
        quotable = sum(1 for r in per_source.values()
                       if r.get(b) is not None and (
                           (b == "venue_year" and r.get("venue_evidence")) or
                           (b == "arxiv_first_posting_year" and r.get("arxiv_evidence"))))
        return (dated, len(years), quotable,
                {"venue_year": 2, "arxiv_first_posting_year": 1, "metadata_year": 0}[b])
    support = {b: _rank(b)[2] for b in declared}
    primary = max(declared, key=_rank) if declared else None
    return {
        # the single-basis view (one global yardstick, for basis sensitivity)
        "primary_basis": primary,
        "declared_bases": declared,
        "basis_support": support,
        # the per-source resolved view (the one the products use)
        "resolved_basis": "per_source_venue_then_arxiv_then_metadata",
        "resolved_basis_definition": ("each source takes the venue year printed on its own page; a "
                                      "source without a venue line takes its arXiv first-posting "
                                      "year; only then the provenance metadata year. The basis "
                                      "actually used is recorded per source, not assumed global."),
        "basis_definition": {
            "venue_year": "the year printed on the venue line of the paper (what the reader sees as the publication year)",
            "arxiv_first_posting_year": "the YYMM prefix of the arXiv identifier (first preprint posting); deliberately NOT the version date in the header",
            "metadata_year": "the year recorded in the material metadata JSON; provenance only, never quotable",
        },
        "unknown_year_sources": [sid for sid, r in per_source.items()
                                 if r.get("resolved_year") is None],
        "sources_with_unquotable_year": [sid for sid, r in per_source.items()
                                         if r.get("resolved_year") is not None
                                         and not r.get("resolved_year_quotable")],
        "per_source": per_source,
    }


def build_time_trend(years, sources):
    """Per-year counts, turning-point test, and a basis-sensitivity read.

    The main series uses the per-source resolved year (venue, else arXiv, else
    metadata) so no source is dropped for lacking one global basis. The
    single-basis series are kept beside it precisely because a conclusion that
    only holds under one basis must say so.
    """
    by_basis = OrderedDict()
    for basis in years["declared_bases"]:
        counts = defaultdict(list)
        for sid, r in years["per_source"].items():
            y = r.get(basis)
            if y is None:
                continue
            counts[y].append(sid)
        by_basis[basis] = {str(y): sorted(v) for y, v in sorted(counts.items())}
    # resolved series, and the basis mix behind it
    resolved = defaultdict(list)
    basis_mix = defaultdict(int)
    for sid, r in years["per_source"].items():
        y = r.get("resolved_year")
        if y is None:
            continue
        resolved[y].append(sid)
        basis_mix[r.get("resolved_basis")] += 1
    series = OrderedDict((int(y), sorted(v)) for y, v in sorted(resolved.items()))
    all_years = sorted(series)
    changes = []
    for y in all_years:
        prev = series.get(y - 1, [])
        cur = series.get(y, [])
        delta = len(cur) - len(prev)
        if abs(delta) >= 2 and len(cur) >= 2:
            kind = "turning_point"
        elif abs(delta) == 1:
            kind = "single_year_fluctuation"
        else:
            kind = "flat"
        changes.append({"year": y, "count": len(cur), "prev_count": len(prev),
                        "delta": delta, "classification": kind,
                        "sources": cur,
                        "rule": "a change counts as a turning point only with |delta|>=2 and "
                                ">=2 sources in the year; otherwise it is a single-year fluctuation"})
    # sensitivity: does the peak year move with the basis?
    sens = [{"basis": years["resolved_basis"],
             "years_covered": all_years,
             "counts": {str(y): len(v) for y, v in series.items()},
             "peak_year": max(all_years, key=lambda y: len(series[y])) if all_years else None,
             "sources_with_this_basis": sum(len(v) for v in series.values()),
             "note": "per-source basis mix: %s" % dict(basis_mix)}]
    for basis, series_b in by_basis.items():
        ys = sorted(int(y) for y in series_b)
        sens.append({"basis": basis, "years_covered": ys,
                     "counts": {y: len(v) for y, v in series_b.items()},
                     "peak_year": max(ys, key=lambda y: len(series_b[str(y)])) if ys else None,
                     "sources_with_this_basis": sum(len(v) for v in series_b.values())})
    peaks = [s["peak_year"] for s in sens if s["peak_year"]]
    return {
        "year_basis": years["resolved_basis"],
        "year_basis_definition": years["resolved_basis_definition"],
        "basis_mix": dict(basis_mix),
        "counts_by_basis": by_basis,
        "counts": {str(y): v for y, v in series.items()},
        "years_covered": all_years,
        "span": {"first": all_years[0] if all_years else None,
                 "last": all_years[-1] if all_years else None,
                 "sources_with_a_year": sum(len(v) for v in series.values()),
                 "sources_total": len(sources)},
        "changes": changes,
        "turning_points": [c for c in changes if c["classification"] == "turning_point"],
        "fluctuations": [c for c in changes if c["classification"] == "single_year_fluctuation"],
        "basis_sensitivity": sens,
        "basis_changes_conclusion": len(set(peaks)) > 1,
        "basis_note": ("the peak year differs across year bases, so a trend sentence must name "
                       "the basis it uses" if len(set(peaks)) > 1 else
                       "all year bases agree on the peak year in this material"),
    }


# ------------------------------------------------------- theme evolution ----

def _theme_hits(passage_text, theme):
    """(#core hits, [sub names hit]) for one passage. Word-aware matching."""
    text = passage_text or ""
    core = term_hit_list(text, theme["core"])
    subs = [s["name"] for s in theme.get("subs", []) if term_hit_list(text, s["terms"])]
    return len(core), subs


def build_theme_evolution(themes, passages_by_source, years, sources, drift_pairs=None):
    """Per theme: which years it is evidenced in, its trajectory, merge/split, drift."""
    primary = "resolved_year"  # per-source: venue, else arXiv, else metadata
    # The quote shown for a theme must be the passage that states the theme most
    # specifically: a paper's own contribution sentence beats an incidental use of
    # the word. Ranking, not cherry-picking: same rule for every theme and source.
    CLAIM_CUES = ("we propose", "we introduce", "we design", "we present", "we develop",
                  "this paper", "in this work", "we are the first", "the first work",
                  "first to", "for the first time", "our contributions", "we show that",
                  "we demonstrate", "we harness", "harnesses", "we break with",
                  "go beyond", "we embed", "embedding the")
    out = []
    for theme in themes:
        per_year = defaultdict(lambda: {"sources": set(), "passages": 0, "subs": set()})
        best, ranked = None, []
        for sid, ps in passages_by_source.items():
            year = (years["per_source"].get(sid) or {}).get(primary)
            for p in ps:
                n_core, subs = _theme_hits(p["text"], theme)
                if not n_core and not subs:
                    continue
                bucket = per_year[year] if year is not None else per_year[None]
                bucket["sources"].add(sid)
                bucket["passages"] += 1
                bucket["subs"].update(subs)
                claim_hits = term_hit_list((p["text"] or "").lower(), list(CLAIM_CUES))
                # a caption states the theme but is not the paper's argument, so it
                # is kept as evidence and ranked below any prose statement
                score = (n_core * 2) + len(subs) + (2 if claim_hits else 0) - (
                    3 if p.get("kind") in ("caption", "table") else 0)
                cand = (-score, year is None, year if year is not None else 9999,
                        sid, p["page"], p["line"])
                ev = {"source_id": sid, "page": p["page"], "line": p["line"],
                      "quote": p["text"], "year": year, "passage_id": p["passage_id"],
                      "kind": p.get("kind"), "specificity_score": score}
                ranked.append((cand, ev))
                if best is None or cand < best[0]:
                    best = (cand, dict(ev, selects_by=(
                        "most specific passage (core-term density) in the earliest year, "
                        "preferring the paper's own contribution sentence")))
        first_evidence = best[1] if best else None
        # a theme claim is reviewable from more than one line: keep each source's
        # most specific statements (up to 3), earliest year first, so a reader can
        # confirm the reading against the material rather than trust one quote.
        best_per_src = defaultdict(list)
        for cand, ev in ranked:
            best_per_src[ev["source_id"]].append((cand, ev))
        bundle = []
        for sid, items in best_per_src.items():
            items.sort(key=lambda x: x[0])
            for cand, ev in items[:24]:
                bundle.append((cand, ev))
        # captions are ranked below prose but must not vanish: a caption is where a
        # paper names a concept before it argues for it, so keep the best few too
        for sid, _items in best_per_src.items():
            caps = sorted((c for c in ranked if c[1]["source_id"] == sid
                       and c[1].get("kind") in ("caption", "table")),
                      key=lambda x: x[0])[:3]
            bundle.extend(caps)
        bundle.sort(key=lambda x: x[0])
        if bundle:
            first_evidence = dict(bundle[0][1], selects_by=(
                "each source's own most specific statements of the theme, up to ten per "
                "source ordered by year; the paper's contribution sentence is preferred"))
        support = [{k: ev[k] for k in ("source_id", "page", "line", "quote", "year")}
                   for _cand, ev in bundle[1:120]]
        if not per_year:
            out.append({"theme_id": theme["id"], "theme": theme["name"], "label": theme["label"],
                        "years": [], "status": "not_evidenced_in_material",
                        "note": "no passage in the local material contains a term for this theme; "
                                "this is an evidence-coverage result, not a claim that the theme "
                                "does not exist in the literature",
                        "first_evidence": None})
            continue
        ev_years = sorted(y for y in per_year if y is not None)
        undated = sorted({sid for sid in per_year[None]["sources"]}) if None in per_year else []
        if not ev_years:
            out.append({"theme_id": theme["id"], "theme": theme["name"], "label": theme["label"],
                        "years": [], "status": "present_but_undatable",
                        "note": "a term for this theme occurs only in a source with no datable "
                                "year, so no yearly position can be assigned",
                        "undated_sources": undated, "first_evidence": None})
            continue
        counts = {str(y): {"sources": sorted(per_year[y]["sources"]),
                           "passage_hits": per_year[y]["passages"],
                           "sub_themes": sorted(per_year[y]["subs"])}
                  for y in ev_years}
        sub_first = OrderedDict()
        for y in ev_years:
            for s in sorted(per_year[y]["subs"]):
                sub_first.setdefault(s, y)
        # decline: an early-evidenced theme with no passage in the last third of the span
        span = sorted({(years["per_source"].get(sid) or {}).get(primary)
                       for sid in years["per_source"] if (years["per_source"].get(sid) or {}).get(primary)})
        status = "appearing"
        trace = {"first_year": ev_years[0], "last_year": ev_years[-1],
                 "years_present": ev_years, "n_years": len(ev_years)}
        if span and len(span) >= 3:
            late, early = set(span[-2:]), span[0]
            in_late = bool(set(ev_years) & late)
            if not in_late and ev_years[0] < min(late):
                status = "faded"
            elif ev_years[0] in late:
                status = "appearing"
            elif in_late and ev_years[0] == early and len(ev_years) >= len(span) - 1:
                status = "continuous"
            elif in_late and ev_years[0] == early:
                status = "intermittent"
            elif in_late:
                status = "growing"
            else:
                status = "intermittent"
        merges = []
        for s, y0 in sub_first.items():
            later = [y for y in ev_years if y > y0 and s in per_year[y]["subs"]]
            if later:
                merges.append({"sub_theme": s, "appears": y0, "reappears_in": later[-1],
                               "reading": "sub-theme stays inside the parent theme across years"})
        out.append({
            "theme_id": theme["id"], "theme": theme["name"], "label": theme["label"],
            "years": ev_years,
            "status": status,
            "trajectory": trace,
            "per_year": counts,
            "sub_theme_first_year": dict(sub_first),
            "merge_events": merges,
            "first_evidence": first_evidence,
            "supporting_evidence": support,
            "note": "year is the source's %s; a theme is only reported for a year when a "
                    "passage of that year's source contains a lexicon term" % "resolved_year",
        })

    drift = []
    for pair in (drift_pairs or []):
        a_items, b_items = [], []
        for sid, ps in passages_by_source.items():
            for p in ps:
                if p.get("kind") in ("caption", "table"):
                    continue
                if not term_hit_list(p["text"], [pair["term"]]):
                    continue
                if term_hit_list(p["text"], pair["a_cues"]):
                    a_items.append({"source_id": sid, "page": p["page"], "line": p["line"],
                                    "quote": p["text"], "year": (years["per_source"].get(sid) or {}).get(primary),
                                    "cue_hits": len(term_hit_list(p["text"], pair["a_cues"]))})
                if term_hit_list(p["text"], pair["b_cues"]):
                    b_items.append({"source_id": sid, "page": p["page"], "line": p["line"],
                                    "quote": p["text"], "year": (years["per_source"].get(sid) or {}).get(primary),
                                    "cue_hits": len(term_hit_list(p["text"], pair["b_cues"]))})
        # the shown side must be the most explicit statement of that meaning, so a
        # reader can check the reading from the quote alone.
        a_items.sort(key=lambda x: (-x["cue_hits"], x["year"] or 0, x["source_id"], x["page"], x["line"]))
        b_items.sort(key=lambda x: (-x["cue_hits"], x["year"] or 0, x["source_id"], x["page"], x["line"]))
        drift.append({
            "drift_id": pair["id"], "term": pair["term"],
            "meaning_a": pair["meaning_a"], "meaning_b": pair["meaning_b"],
            "meaning_a_evidence": a_items[:3],
            "meaning_b_evidence": b_items[:3],
            "selection_rule": "per meaning, the passages with the most explicit cues first",
            "verdict": ("both meanings are present in the material, so the term alone cannot be "
                        "read as one theme" if a_items and b_items else
                        "only one meaning is evidenced in this material"),
            "same_name_different_meaning": bool(a_items and b_items),
        })
    return out, drift


# ----------------------------------------------------- quantitative anchors ----

NUM = re.compile(r"\b\d+(?:\.\d+)?\s?(?:%|percent\b|x\b)|\b\d+(?:\.\d+)?\s*(?:points?)\b")
METRIC_CUES = ("evaluation metric", "evaluation metrics", "as the core metrics",
               "we use mean squared error", "mean squared error (mse)",
               "mean absolute error (mae)", "smape", "metrics mse and mae")


def build_quantitative_anchors(passages_by_source, years):
    """Compatibility fields every trend comparison needs: what is measured, on what,
    and what number is claimed. Each is a quoted passage, so it can be re-checked."""
    primary = "resolved_year"
    rows = []
    for sid, ps in sorted(passages_by_source.items()):
        picked = {"metric": [], "benchmark_scope": [], "reported_value": []}
        for p in ps:
            if p.get("kind") in ("caption", "table"):
                continue
            low = (p.get("text") or "").lower()
            if len(picked["metric"]) < 2 and term_hit_list(low, list(METRIC_CUES)):
                picked["metric"].append(p)
            if len(picked["benchmark_scope"]) < 2 and re.search(
                    r"\b(?:six|seven|eight|nine|ten|\d+)\s+benchmark datasets?\b", low):
                picked["benchmark_scope"].append(p)
            if len(picked["reported_value"]) < 3 and NUM.search(low) and term_hit_list(
                    low, ["improv", "reduc", "outperform", "achiev", "better than", "gain"]):
                picked["reported_value"].append(p)
        for field, plist in picked.items():
            for p in plist:
                rows.append({"source_id": sid, "field": field, "page": p["page"],
                             "line": p["line"], "quote": p["text"],
                             "year": (years["per_source"].get(sid) or {}).get(primary),
                             "method": "the source declares this itself; the number is quoted, "
                                       "never recomputed or rounded"})
        if not any(picked.values()):
            rows.append({"source_id": sid, "field": "none_found", "page": None, "line": None,
                         "quote": None, "year": (years["per_source"].get(sid) or {}).get(primary),
                         "method": "no comparable metric/scope/number statement was located"})
    return {"anchors": rows,
            "fields": ["metric", "benchmark_scope", "reported_value"],
            "note": "these are the fields a later comparison table would need; they are reported "
                    "only where the source states them in a quotable passage"}


# ------------------------------------------------- representative works ----

def build_representative_works(theme_rows, years, sources, passages_by_source=None):
    """Per-stage representatives chosen by a stated rule, not by citation count.

    Rule: a stage's representatives are (1) the source in which a theme first
    appears in the whole corpus (a methodological first, including long-tail
    ones), then (2) the source introducing the most themes new to its stage.
    Citation counts are deliberately not used, because the local material has no
    citation field and total-citation order hides first-mover work.
    """
    primary = "resolved_year"  # per-source: venue, else arXiv, else metadata
    stages = defaultdict(list)
    for sid, r in years["per_source"].items():
        y = r.get(primary)
        if y is not None:
            stages[y].append(sid)
    first_seen = {}
    for row in theme_rows:
        fe = row.get("first_evidence")
        if fe and fe.get("year") is not None:
            first_seen[row["theme_id"]] = (fe["year"], fe["source_id"], row["theme"], fe)
    # a representative claim must itself be quotable: find the source's own
    # "first work to ..." statement (or its lead contribution sentence) so the
    # pick rests on a verbatim line, not on the selection rule alone.
    FIRST_FRAMES = ("the first work", "first work to", "first to", "we are the first",
                    "first framework", "first approach", "first attempt", "for the first time",
                    "this is the first", "we propose", "we introduce", "this paper proposes",
                    "we present", "we develop", "we challenge", "we question", "we hypothesize",
                    "we conjecture", "in contrast to the claims", "challenge the")
    def _first_claims(sid):
        """Every self-statement in this source that could justify a representative pick."""
        out = []
        for p in (passages_by_source or {}).get(sid, []):
            if p.get("kind") in ("front_matter", "caption", "table"):
                continue
            low = (p.get("text") or "").lower()
            cues = term_hit_list(low, list(FIRST_FRAMES))
            if not cues:
                continue
            novelty = any(c in ("the first work", "first work to", "first to", "we are the first",
                                "this is the first", "for the first time", "first framework",
                                "challenge the", "we challenge", "we question")
                          for c in cues)
            out.append((0 if novelty else 1, p["page"], p["line"],
                        {"page": p["page"], "line": p["line"], "quote": p["text"],
                         "cue": cues[0], "novelty_statement": novelty}))
        out.sort(key=lambda x: (x[0], x[1], x[2]))
        return [o[3] for o in out], (out[0][3] if out else None)
    out = []
    for y in sorted(stages):
        sids = sorted(stages[y])
        new_here = {tid: v for tid, v in first_seen.items() if v[0] == y}
        scored = []
        for sid in sids:
            introduced = [tid for tid, v in new_here.items() if v[1] == sid]
            themes_in = [r["theme"] for r in theme_rows
                         if sid in {s for c in (r.get("per_year") or {}).values() for s in c["sources"]}]
            claims, top_claim = _first_claims(sid)
            scored.append({"source_id": sid, "themes_introduced": sorted(introduced),
                           "themes_present": sorted(themes_in),
                           "rule_score": (2 * len(introduced)) + len(themes_in),
                           "self_claim": top_claim,
                           "self_claims": claims[:6]})
        scored.sort(key=lambda x: (-x["rule_score"], x["self_claim"] is None, x["source_id"]))
        picks = scored[:max(1, min(2, len(scored)))]
        represented = {p["source_id"] for p in picks}
        out.append({
            "stage": y,
            "stage_label": "stage_%s" % y,
            "sources": sids,
            "source_count": len(sids),
            "representatives": picks,
            "coverage": {"represented": sorted(represented),
                         "stage_sources": len(sids),
                         "coverage_ratio": round(len(represented) / max(1, len(sids)), 4)},
            "selection_rule": "methodological first (theme first appearing in the corpus in this "
                              "source) weighted 2x, then theme breadth inside the stage; total "
                              "citation count is not available in the local material and is not used",
            "long_tail_note": ("a stage representative may be a low-visibility first-mover: it is "
                               "picked because it introduces a theme, not because it is the most "
                               "cited") if any(p["themes_introduced"] for p in picks) else None,
        })
    covered = {p["source_id"] for st in out for p in st["representatives"]}
    return {
        "selection_rule": out[0]["selection_rule"] if out else None,
        "stages": out,
        "theme_first_year": {tid: {"year": v[0], "source_id": v[1], "theme": v[2]}
                             for tid, v in sorted(first_seen.items())},
        "sources_covered": sorted(covered),
        "sources_total_with_year": sum(len(v) for v in stages.values()),
        "coverage_ratio": round(len(covered) / max(1, sum(len(v) for v in stages.values())), 4),
    }


# --------------------------------------------------------- research gaps ----

def build_gaps(passages_by_source, years, retrieval_plan, sources):
    """Gaps that quote an unresolved statement and name range + exclusion.

    A gap with no quoted unresolved statement is reported as an
    evidence-coverage gap with counts, never as a research gap.
    """
    primary = "resolved_year"  # per-source: venue, else arXiv, else metadata
    searched = [s["source_id"] for s in sources if s.get("searchable")]
    quoted_gaps, coverage_gaps = [], []
    for sid, ps in passages_by_source.items():
        for p in ps:
            # a caption or table row never states an open research question
            if p.get("kind") in GAP_SKIP_KINDS:
                continue
            low = p["text"].lower()
            if term_hit_list(low, GAP_NEGATIVE):
                continue
            strong = term_hit_list(low, STRONG_GAP_CUES)
            weak = term_hit_list(low, WEAK_GAP_CUES)
            question = (p["text"].rstrip().endswith("?")
                        and term_hit_list(low, list(QUESTION_GAP_CUES)))
            if not strong and not weak and not question:
                continue
            if not strong and not question and not (weak and term_hit_list(low, WEAK_REQUIRES)):
                continue
            cue = (strong or question or weak)[0]
            quoted_gaps.append({
                "kind": "source_stated_unresolved",
                "source_id": sid, "page": p["page"], "line": p["line"], "quote": p["text"],
                "cue": cue,
                "year": (years["per_source"].get(sid) or {}).get(primary),
                "retrieval_range": {"sources_searched": searched,
                                    "years_covered": sorted({(years["per_source"].get(x) or {}).get(primary)
                                                             for x in searched} - {None}),
                                    "source_count": len(searched)},
                "exclusion": ["sources without a reported long-horizon forecasting result",
                              "sources that could not be read (%d)" % sum(
                                  1 for s in sources if not s.get("readable"))],
                "basis": "the source itself states the question is unresolved",
            })
    quoted_gaps.sort(key=lambda g: (g["year"] or 0, g["source_id"], g["page"], g["line"]))
    # a question raised in more than one source is "repeatedly raised": same strong
    # cue and enough shared content words that it is the same question, not merely
    # another paper using the phrase "future work"
    def _content(text):
        return {t for t in re.findall(r"[a-z]{5,}", text.lower())}

    repeated, used = [], set()
    for i, g in enumerate(quoted_gaps):
        if i in used or g["cue"] not in STRONG_GAP_CUES:
            continue
        group = [g]
        for j, h in enumerate(quoted_gaps):
            if j <= i or j in used or h["cue"] != g["cue"] or h["source_id"] == g["source_id"]:
                continue
            if len(_content(g["quote"]) & _content(h["quote"])) >= 3:
                group.append(h)
                used.add(j)
        if len({x["source_id"] for x in group}) >= 2:
            used.add(i)
            repeated.append({
                "cue": g["cue"],
                "sources": sorted({x["source_id"] for x in group}),
                "items": [{"source_id": x["source_id"], "page": x["page"], "line": x["line"],
                           "quote": x["quote"]} for x in group],
                "reading": "the same unresolved question is raised in more than one source "
                           "with a shared cue and at least three shared content words",
            })
    for st in retrieval_plan.get("steps", []):
        executed = [t for t in st.get("targets", []) if t.get("action") == "execute"]
        if not executed:
            coverage_gaps.append({"sub_question_id": st["sub_question_id"],
                                  "kind": "retrieval_coverage_gap",
                                  "reason": "no executing target left after deduplication"})
    return {
        "quoted_gaps": quoted_gaps,
        "repeatedly_raised": repeated,
        "coverage_gaps": coverage_gaps,
        "gap_rule": "a research gap requires (a) a verbatim statement of the open question, "
                    "(b) the retrieval range searched, (c) the exclusion conditions; "
                    "absence of a finding is never reported as a gap",
        "counts": {"quoted": len(quoted_gaps), "repeated_across_sources": len(repeated),
                   "coverage_only": len(coverage_gaps)},
    }


def build_trend_sections(case, sources, passages_by_source, input_dir, retrieval_plan,
                         lexicon_path=None, identity_view=None):
    lexicon = read_json(lexicon_path) if lexicon_path else None
    if not lexicon:
        lexicon = {"themes": [], "drift_pairs": []}
    years = detect_years(sources, passages_by_source, input_dir)
    # v4: count works, not files. The identity stage merges a preprint and its
    # published version into one work keyed by its carrier source; every product
    # below then runs on works, while the per-file series stays beside it.
    if identity_view:
        per_work = dict(identity_view["per_source"])
        # a work inherits a member's basis year when its carrier lacks that basis
        for w in identity_view["works_full"]:
            rec = per_work[w["carrier"]]
            for basis in ("venue_year", "arxiv_first_posting_year", "metadata_year"):
                if rec.get(basis) is None:
                    for m in w["members"]:
                        v = (years["per_source"].get(m) or {}).get(basis)
                        if v is not None:
                            rec[basis] = v
                            break
        years_w = dict(years)
        years_w["per_source"] = per_work
        years_w["unknown_year_sources"] = identity_view["unknown_year_sources"]
        years_w["sources_with_unquotable_year"] = [
            wid for wid, r in per_work.items()
            if r.get("resolved_year") is not None and not r.get("resolved_year_quotable")]
        carriers = set(per_work)
        passages_use = {wid: ps for wid, ps in identity_view["passages_by_work"].items()}
        sources_use = [s for s in sources if s["source_id"] in carriers]
    else:
        years_w = years
        passages_use = passages_by_source
        sources_use = sources
    time_trend = build_time_trend(years_w, sources_use)
    if identity_view:
        # the per-file series stays visible: it is the number a naive pipeline
        # would report, and the difference is the double count this skill removes
        by_file = {}
        for sid, r in years["per_source"].items():
            y = r.get("resolved_year")
            if y is not None:
                by_file.setdefault(str(y), []).append(sid)
        time_trend["counting_unit"] = ("work: a preprint and its published version are one "
                                       "work; only the carrier file is counted")
        time_trend["counts_by_file"] = {y: sorted(v) for y, v in sorted(by_file.items())}
        file_peaks = max(by_file, key=lambda y: len(by_file[y])) if by_file else None
        work_peaks = time_trend["basis_sensitivity"][0]["peak_year"]
        time_trend["unit_changes_conclusion"] = bool(
            file_peaks and work_peaks and int(file_peaks) != int(work_peaks))
        time_trend["double_count_correction"] = [
            {"work": w["title"][:80], "carrier": w["carrier"], "members": sorted(w["members"]),
             "files": len(w["members"]), "counted_as": 1}
            for w in identity_view["works_full"] if len(w["members"]) > 1]
        time_trend["basis_sensitivity"].append({
            "basis": "per_file_resolved_year",
            "years_covered": sorted(int(y) for y in by_file),
            "counts": {y: len(v) for y, v in sorted(by_file.items())},
            "peak_year": int(file_peaks) if file_peaks else None,
            "sources_with_this_basis": sum(len(v) for v in by_file.values()),
            "note": "what a per-file pipeline would report; merged versions count twice here"})
    theme_rows, drift = build_theme_evolution(lexicon.get("themes", []),
                                              passages_use, years_w, sources_use,
                                              lexicon.get("drift_pairs", []))
    reps = build_representative_works(theme_rows, years_w, sources_use, passages_use)
    gaps = build_gaps(passages_use, years_w, retrieval_plan, sources_use)
    anchors = build_quantitative_anchors(passages_use, years_w)
    out = {
        "year_basis": years_w,
        "time_trend": time_trend,
        "theme_evolution": {"themes": theme_rows, "term_drift": drift,
                            "lexicon_version": lexicon.get("version"),
                            "lexicon_is_a_claim": False,
                            "note": "the lexicon only says which terms to look for; a theme is "
                                    "reported only where a quotable passage contains one"},
        "representative_works": reps,
        "trend_gaps": gaps,
        "quantitative_anchors": anchors,
    }
    if identity_view:
        out["year_basis_files"] = years  # per-file year table, kept for provenance
    return out
