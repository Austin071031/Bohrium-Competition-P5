"""Validation + independent recomputation for the frontier dossier.

The agent supplies semantic annotations (themes, term drift, representatives,
gaps, conflicts, synthesis). This module treats them as *claims*: every quote
must be verbatim on the cited page of the cited source, every source must exist,
and every count is recomputed from the resolved sources rather than trusted.
A rejected claim is reported with its reason, never silently dropped or kept.
"""

import os

import tcommon as C

# ------------------------------------------------------------------ resolve

def _rec_get(rec, keys):
    if not isinstance(rec, dict):
        return None
    low = {str(k).lower(): k for k in rec}
    for w in keys:
        if w.lower() in low:
            return rec[low[w.lower()]]
    return None


def _rec_year(rec):
    y = _rec_get(rec, ("year", "published_year", "publication_year", "date"))
    if isinstance(y, int):
        return y if 1900 <= y <= 2100 else None
    if isinstance(y, str):
        m = C.YEAR_RE.search(y)
        return int(m.group(0)) if m else None
    return None


def _records(case, input_dir):
    recs = []

    def add(o):
        if isinstance(o, list):
            for x in o:
                add(x)
        elif isinstance(o, dict):
            if _rec_get(o, ("title", "name")) or _rec_get(o, ("arxiv_id", "arxiv", "doi")):
                recs.append(o)
            else:
                for v in o.values():
                    if isinstance(v, (list, dict)):
                        add(v)

    if case.get("records") is not None:
        add(case["records"])
    for rel in case.get("_materials", []):
        if C.is_metadata_file(rel):
            try:
                import json
                with open(os.path.join(input_dir, rel), "r", encoding="utf-8") as fh:
                    add(json.load(fh))
            except Exception:
                pass
    return recs


def _title(pages):
    if not pages:
        return ""
    lines = [ln.strip() for ln in pages[min(pages)].splitlines()]
    cand = []
    for ln in lines[:40]:
        low = ln.lower()
        if low.startswith(("abstract", "arxiv:", "doi", "keywords")):
            break
        if "@" in ln or "{" in ln or ln.count(",") >= 3:
            continue
        if any(w in low for w in ("university", "institute", "department", "abstract")):
            continue
        if 15 <= len(ln) <= 200:
            letters = sum(c.isalpha() for c in ln)
            if letters >= 12 and letters / max(1, len(ln)) > 0.7 and 3 <= len(ln.split()) <= 24:
                cand.append(ln)
    return max(cand, key=len) if cand else C.norm(" ".join(lines[:3]))[:160]


def resolve_sources(case, input_dir):
    recs = _records(case, input_dir)
    mats = [m for m in case.get("_materials", []) if not m.startswith("_")]
    files = []
    for rel in mats:
        if C.is_metadata_file(rel):
            continue
        if rel.lower().endswith((".pdf", ".txt", ".md")):
            files.append(rel)
    # map records -> file by the record's file field or basename match
    by_file = {}
    for r in recs:
        f = _rec_get(r, ("file", "path", "filename", "material"))
        if isinstance(f, str):
            for rel in files:
                if rel.endswith(os.path.basename(f)) or f.endswith(os.path.basename(rel)):
                    by_file[rel] = r
    sources, unreadable = [], []
    for i, rel in enumerate(sorted(files), 1):
        pages, note = C.load_pages(os.path.join(input_dir, rel), rel)
        if not pages:
            unreadable.append({"material": rel, "reason": note or "empty"})
            continue
        rec = by_file.get(rel)
        p1 = " ".join(pages[k] for k in sorted(pages)[:2])
        vy, vpg, vline = C.venue_year(pages)
        ay, apg, aid_pdf = C.arxiv_first_posting(pages)
        my = _rec_year(rec) if rec else None
        helper = " ".join(pages[k] for k in sorted(pages)[:2])
        sid = None
        if rec is not None:
            raw = _rec_get(rec, ("source_id", "id", "name"))
            if isinstance(raw, str) and raw.strip():
                sid = raw.strip()
        sid = sid or ("S%02d" % i)
        venue = _rec_get(rec, ("venue", "journal", "conference", "publication")) if rec else None
        if not venue and vline:
            venue = vline[:60]
        title = (_rec_get(rec, ("title", "name")) if rec else None) or _title(pages)
        authors = _rec_get(rec, ("authors", "author")) if rec else None
        if isinstance(authors, list):
            authors = ", ".join(str(a) for a in authors)
        year_keys = []
        if vy:
            year_keys.append({"basis": "venue_year", "year": vy, "page": vpg})
        if ay:
            year_keys.append({"basis": "arxiv_first_posting_year", "year": ay, "page": apg})
        if my:
            year_keys.append({"basis": "metadata_year", "year": my, "page": None})
        resolved = vy or my or ay or None
        resolved_basis = ("venue_year" if vy else "metadata_year" if my
                          else "arxiv_first_posting_year" if ay else "no_year")
        sources.append({
            "sid": sid, "file": rel, "pages": pages,
            "title": str(title), "authors": str(authors or ""),
            "venue": str(venue or ""), "year_keys": year_keys,
            "resolved_year": resolved, "resolved_basis": resolved_basis,
            "arxiv_id": C.arxiv_id_of(helper) or (_rec_get(rec, ("arxiv_id", "arxiv")) if rec else None),
            "doi": C.doi_of(" ".join(pages.values())),
            "norm": {pg: C.norm(txt) for pg, txt in pages.items()},
        })
    return {"sources": sources, "unreadable": unreadable, "records": recs,
            "by_sid": {s["sid"]: s for s in sources},
            "by_file": {s["file"]: s for s in sources}}


# ------------------------------------------------------------------- lookup

def _pick_source(lookup, spec):
    """Resolve a source reference (sid, filename, or basename) to a source dict."""
    if not isinstance(spec, str):
        return None
    ref = spec.strip()
    if ref in lookup["by_sid"]:
        return lookup["by_sid"][ref]
    for f, s in lookup["by_file"].items():
        if ref == f or ref == os.path.basename(f) or f.endswith(ref):
            return s
    for s in lookup["sources"]:
        if ref.lower() in s["file"].lower() or ref.lower() == s["sid"].lower():
            return s
    return None


def check_quote(lookup, source_ref, page, quote):
    """Return dict: ok, sid, file, page, repaired, reason."""
    src = _pick_source(lookup, source_ref)
    if src is None:
        return {"ok": False, "reason": "source_not_found:%s" % source_ref}
    if not isinstance(quote, str) or len(C.norm(quote)) < 8:
        return {"ok": False, "reason": "quote_too_short_or_missing", "sid": src["sid"]}
    try:
        pg = int(page)
    except Exception:
        pg = None
    if pg in src["norm"] and C.contains_verbatim(src["norm"][pg], quote):
        return {"ok": True, "sid": src["sid"], "file": src["file"], "page": pg, "repaired": False}
    # search every page; a unique hit repairs the locator (recorded), otherwise reject
    hits = [p for p in sorted(src["norm"]) if C.contains_verbatim(src["norm"][p], quote)]
    if len(hits) == 1:
        return {"ok": True, "sid": src["sid"], "file": src["file"], "page": hits[0],
                "repaired": True, "cited_page": pg, "reason": "locator_repaired"}
    return {"ok": False, "sid": src["sid"], "file": src["file"], "page": pg,
            "reason": "locator_mismatch" if hits else "quote_not_verbatim"}


def _looks_numeric(s):
    import re
    return bool(re.search(r"\b\d+(?:\.\d+)?\s?(?:%|percent|x|points?)\b", C.norm(s)))


# ------------------------------------------------------------- validation

def _ev(lookup, ev, section):
    """Validate one evidence object {source, page, quote}. Returns (row|None, reject|None)."""
    if not isinstance(ev, dict):
        return None, {"section": section, "reason": "evidence_not_object"}
    chk = check_quote(lookup, ev.get("source") or ev.get("source_id") or ev.get("file"),
                      ev.get("page", ev.get("page_n")), ev.get("quote"))
    if not chk["ok"]:
        return None, {"section": section, "reason": chk["reason"], "source": ev.get("source"),
                      "page": ev.get("page"), "quote": (ev.get("quote") or "")[:160]}
    src = lookup["by_sid"][chk["sid"]]
    return {"sid": src["sid"], "file": src["file"], "page": chk["page"],
            "repaired": chk["repaired"], "quote": ev.get("quote"),
            "verbatim_ok": True, "year": src["resolved_year"],
            "venue": src["venue"], "supports": section,
            "comparison_fields": {
                "year": src["resolved_year"],
                "theme": (ev.get("theme") or "").strip() or None,
                "stage": (ev.get("stage") or "").strip() or None,
                "metric": (ev.get("metric") or "").strip() or None,
                "reported_value": (ev.get("reported_value") or "").strip() or None,
            },
            "inclusion_reason": (ev.get("inclusion_reason") or "").strip() or (
                "verbatim quote on the cited page of a local source; admitted for %s" % section)}, None


def validate_annotations(ann, lookup):
    """Turn agent annotations into validated claims + rejected list + evidence rows."""
    ann = ann if isinstance(ann, dict) else {}
    evidence, rejected = [], []
    sections = {}
    limits = []

    def add_ev(ev, section):
        row, rej = _ev(lookup, ev, section)
        if rej:
            rejected.append(rej)
            return None
        row["evidence_id"] = "E%04d" % (len(evidence) + 1)
        evidence.append(row)
        return row

    # ---- themes
    themes = []
    for t in ann.get("themes") or []:
        if not isinstance(t, dict) or not t.get("name"):
            continue
        evs = []
        for ev in t.get("evidence") or []:
            row = add_ev(ev, "theme_evolution")
            if row:
                evs.append(row)
        if not evs:
            rejected.append({"section": "theme_evolution", "reason": "theme_without_valid_quote",
                             "theme": str(t.get("name"))[:80]})
            continue
        years = sorted({e["year"] for e in evs if e["year"]})
        themes.append({
            "name": str(t.get("name")).strip(),
            "definition": (t.get("definition") or "").strip(),
            "first_year": min(years) if years else None,
            "years": years,
            "status": (t.get("status") or "present").strip(),
            "parent": t.get("parent"),
            "children": t.get("children") or [],
            "evidence_ids": [e["evidence_id"] for e in evs],
            "sources": sorted({e["sid"] for e in evs}),
            "evidence": [{"source": e["sid"], "page": e["page"], "quote": e["quote"]} for e in evs],
        })
    sections["themes"] = themes

    # ---- term drift
    drifts = []
    for d in ann.get("term_drift") or []:
        if not isinstance(d, dict) or not d.get("term"):
            continue
        sides = []
        for key in ("sense_a", "sense_b"):
            side = d.get(key) if isinstance(d.get(key), dict) else {}
            row = add_ev({"source": side.get("source"), "page": side.get("page"),
                          "quote": side.get("quote")}, "theme_evolution.term_drift")
            if row:
                sides.append({"meaning": (side.get("meaning") or "").strip(),
                              "source": row["sid"], "page": row["page"],
                              "quote": row["quote"], "evidence_id": row["evidence_id"],
                              "year": row["year"]})
        if len(sides) == 2:
            same_src = sides[0]["source"] == sides[1]["source"]
            drifts.append({"term": str(d["term"]).strip(),
                           "same_name_different_meaning": True,
                           "together_in_same_source": same_src,
                           "sense_a": sides[0], "sense_b": sides[1]})
        else:
            rejected.append({"section": "theme_evolution.term_drift", "reason": "need_two_verbatim_senses",
                             "term": str(d.get("term"))[:60]})
    sections["term_drift"] = drifts

    # ---- representative works
    reps = []
    for r in ann.get("representative_works") or []:
        if not isinstance(r, dict):
            continue
        row = add_ev({"source": r.get("source") or r.get("source_id"),
                      "page": r.get("page"), "quote": r.get("quote") or r.get("claim_quote")},
                     "representative_works")
        if not row:
            rejected.append({"section": "representative_works", "reason": "no_valid_quote",
                             "source": r.get("source")})
            continue
        src = lookup["by_sid"][row["sid"]]
        reps.append({"source": row["sid"], "file": row["file"], "page": row["page"],
                     "year": src["resolved_year"], "stage": (r.get("stage") or
                     (str(src["resolved_year"]) if src["resolved_year"] else "undated")),
                     "rule": (r.get("rule") or r.get("why_representative") or "").strip(),
                     "claim_quote": row["quote"], "evidence_id": row["evidence_id"]})
    sections["representative_works"] = reps

    # ---- gaps
    gaps = []
    for g in ann.get("research_gaps") or []:
        if not isinstance(g, dict):
            continue
        row = add_ev({"source": g.get("source") or g.get("source_id"),
                      "page": g.get("page"), "quote": g.get("quote")},
                     "research_gaps")
        if not row:
            rejected.append({"section": "research_gaps", "reason": "no_valid_quote",
                             "statement": str(g.get("statement"))[:80]})
            continue
        rr = (g.get("retrieval_range") or "").strip()
        ex = (g.get("exclusion") or "").strip()
        if not rr or not ex:
            rejected.append({"section": "research_gaps", "reason": "missing_retrieval_range_or_exclusion",
                             "statement": str(g.get("statement"))[:80]})
            continue
        repeated = [s for s in (g.get("repeated_in") or [])
                    if _pick_source(lookup, s) is not None]
        gaps.append({"statement": (g.get("statement") or "").strip(),
                     "source": row["sid"], "file": row["file"], "page": row["page"],
                     "quote": row["quote"], "evidence_id": row["evidence_id"],
                     "retrieval_range": rr, "exclusion": ex,
                     "repeated_in": sorted(set(repeated)),
                     "repeatedly_raised": len(set(repeated)) >= 1,
                     "type": (g.get("type") or "unresolved_question").strip()})
    sections["research_gaps"] = gaps

    # ---- conflicts
    conflicts = []
    for cf in ann.get("conflicts") or []:
        if not isinstance(cf, dict):
            continue
        a, b = cf.get("side_a") or {}, cf.get("side_b") or {}
        ra = add_ev({"source": a.get("source"), "page": a.get("page"), "quote": a.get("quote")},
                    "conflicts")
        rb = add_ev({"source": b.get("source"), "page": b.get("page"), "quote": b.get("quote")},
                    "conflicts")
        if ra and rb:
            conflicts.append({"topic": (cf.get("topic") or "").strip(),
                              "status": (cf.get("status") or "unresolved").strip(),
                              "strength": (cf.get("strength") or "direct_contradiction").strip(),
                              "scope": (cf.get("scope") or "").strip(),
                              "side_a": {"claim": (a.get("claim") or "").strip(), "source": ra["sid"],
                                         "page": ra["page"], "quote": ra["quote"],
                                         "evidence_id": ra["evidence_id"]},
                              "side_b": {"claim": (b.get("claim") or "").strip(), "source": rb["sid"],
                                         "page": rb["page"], "quote": rb["quote"],
                                         "evidence_id": rb["evidence_id"]}})
        else:
            rejected.append({"section": "conflicts", "reason": "need_two_verbatim_sides",
                             "topic": str(cf.get("topic"))[:80]})
    sections["conflicts"] = conflicts

    # ---- synthesis
    synth = []
    for s in ann.get("synthesis") or []:
        if not isinstance(s, dict) or not s.get("conclusion"):
            continue
        evs = []
        for ev in s.get("evidence") or []:
            row = add_ev(ev, "synthesis")
            if row:
                evs.append(row)
        if evs:
            synth.append({"conclusion": str(s["conclusion"]).strip(),
                          "evidence_ids": [e["evidence_id"] for e in evs],
                          "sources": sorted({e["sid"] for e in evs})})
        else:
            rejected.append({"section": "synthesis", "reason": "conclusion_without_valid_evidence",
                             "conclusion": str(s.get("conclusion"))[:80]})
    sections["synthesis"] = synth

    return {"sections": sections, "evidence": evidence, "rejected": rejected}


# ------------------------------------------------------------- recompute

def recompute(lookup, validated, ann, auto=False):
    """Recompute the quantitative layer from the resolved sources (never trusted)."""
    import re
    srcs = lookup["sources"]
    # per-basis counts
    variants = {}
    for basis in ("venue_year", "arxiv_first_posting_year", "metadata_year"):
        c = {}
        for s in srcs:
            y = next((k["year"] for k in s["year_keys"] if k["basis"] == basis), None)
            if y:
                c[y] = c.get(y, 0) + 1
        variants[basis] = c
    resolved_counts = {}
    for s in srcs:
        if s["resolved_year"]:
            resolved_counts[s["resolved_year"]] = resolved_counts.get(s["resolved_year"], 0) + 1
    variants["resolved"] = resolved_counts

    def peak(c):
        return max(c, key=lambda y: (c[y], -y)) if c else None

    peaks = {k: peak(v) for k, v in variants.items()}
    distinct = {p for p in peaks.values() if p}
    chosen_basis = (ann.get("time_trend") or {}).get("year_basis") if isinstance(ann, dict) else None
    if chosen_basis not in variants:
        chosen_basis = "resolved"
    counts = variants[chosen_basis]
    years = sorted(counts)
    changes = []
    for a, b in zip(years, years[1:]):
        delta = counts[b] - counts[a]
        kind = "turning_point" if (abs(delta) >= 2 and counts[b] >= 2) else "single_year_fluctuation"
        changes.append({"from": a, "to": b, "delta": delta, "classification": kind,
                        "rule": "|delta|>=2 and at least 2 works in the later year"})
    tp_claims = []
    for tp in ((ann.get("time_trend") or {}).get("turning_points") or []) if isinstance(ann, dict) else []:
        if isinstance(tp, dict) and tp.get("year"):
            tp_claims.append({"year": tp.get("year"), "direction": tp.get("direction"),
                              "is_turning_point": bool(tp.get("is_turning_point")),
                              "because": (tp.get("because") or "").strip()})
    time_trend = {
        "year_basis": chosen_basis,
        "year_basis_definition": "resolved = venue year (pages 1-2), else metadata year, else arXiv first-posting year (YYMM on page 1); per-source evidence in sources[]",
        "counts": counts,
        "counts_by_basis": variants,
        "peaks_by_basis": peaks,
        "basis_changes_conclusion": len(distinct) > 1,
        "changes": changes,
        "turning_points": [c for c in changes if c["classification"] == "turning_point"],
        "fluctuations": [c for c in changes if c["classification"] == "single_year_fluctuation"],
        "turning_point_claims": tp_claims,
        "source_years": [{"source_id": s["sid"], "file": s["file"], "resolved_year": s["resolved_year"],
                          "basis": s["resolved_basis"], "year_keys": s["year_keys"]} for s in srcs],
    }

    themes = validated["sections"]["themes"]
    rep = validated["sections"]["representative_works"]
    stages = sorted({r["stage"] for r in rep})
    all_years = sorted({s["resolved_year"] for s in srcs if s["resolved_year"]})
    covered_years = sorted({str(r["year"]) for r in rep if r["year"]})
    terms_per_year = {}
    for t in themes:
        for y in t["years"]:
            terms_per_year.setdefault(str(y), []).append(t["name"])
    theme_evolution = {
        "themes": themes,
        "terms_per_year": terms_per_year,
        "term_drift": validated["sections"]["term_drift"],
        "theme_rule": "a theme is reported only with a verbatim quote on a named source; years are recomputed from the resolved year of its evidence sources",
    }
    representative = {
        "stages": rep,
        "selection_rule": "method-first: the source that first proposed the stage's method, not total citation order (citation counts are unavailable in the material)",
        "stage_coverage": {"stages_with_representative": stages,
                           "years_with_representative": covered_years,
                           "years_without_representative": [str(y) for y in all_years if str(y) not in covered_years]},
        "coverage_ratio": (round(len(covered_years) / float(len(all_years)), 4) if all_years else None),
    }
    research_gaps = {
        "quoted_gaps": validated["sections"]["research_gaps"],
        "gap_rule": "a gap needs a verbatim unresolved statement + retrieval range + exclusion conditions",
    }
    return {
        "time_trend": time_trend,
        "theme_evolution": theme_evolution,
        "representative_works": representative,
        "research_gaps": research_gaps,
        "conflicts": validated["sections"]["conflicts"],
        "synthesis": validated["sections"]["synthesis"],
    }
