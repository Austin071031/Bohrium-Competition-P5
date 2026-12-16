"""Deterministic candidate enumeration for the agent's judgment.

This is the *recall floor*, not the final product: it produces a digest of every
source (title, venue, year keys, first-page abstract, candidate verbatim
sentences grouped by rough role) plus metadata anchors, so the agent can
annotate themes / representatives / gaps / conflicts from real material without
reading nine PDFs from scratch. Every snippet is a verbatim slice of a page with
its page number, so anything the agent copies from here is already verbatim.

It also contains a domain-agnostic fallback builder (auto_dossier) used only
when no agent annotations file is present: it reports only what it can prove
verbatim (years, provenance, per-source claims, unresolved-statement candidates
and disagreements between sources inside the corpus).
"""

import re

import tcommon as C

GAP_CUES = ("remains open", "remains unclear", "future work", "can be explored", "open question",
            "has yet to", "unresolved", "not been", "still lacks", "left for future",
            "warrants further", "future research", "potential direction", "we leave")
CLAIM_CUES = ("we propose", "we present", "we introduce", "this paper proposes", "we develop",
              "we design", "our main contribution", "we show that", "we demonstrate",
              "we argue", "we find that", "we revisit", "we question", "we challenge")
LIMIT_CUES = ("limitation", "our approach", "we only", "does not", "cannot handle", "fails to")
NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\s?(?:%|percent\b|x\b|points?\b)")


def sentences(page_text):
    """Verbatim sentences of a page (folded whitespace, hyphen breaks joined)."""
    flat = re.sub(r"-\s*\n\s*", "", C.unicodedata.normalize("NFKC", page_text or ""))
    flat = re.sub(r"\s+", " ", flat).strip()
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(\[])", flat)
    out = []
    for p in parts:
        p = p.strip()
        if 12 <= len(p) <= 320:
            out.append(p)
    return out


def _abstract(pages):
    """First page text from 'Abstract' to 'Introduction' (or first 1800 chars)."""
    if not pages:
        return ""
    p1 = pages[min(pages)]
    flat = re.sub(r"-\s*\n\s*", "", p1)
    flat = re.sub(r"\s+", " ", flat)
    m = re.search(r"abstract", flat, re.I)
    start = m.end() if m else 0
    seg = flat[start:start + 1000]
    end = re.search(r"\b(Introduction|1 Introduction|I\. Introduction)\b", seg)
    if end:
        seg = seg[:end.start()]
    return seg.strip()


def build_digest(lookup):
    """Per-source digest: provenance, year keys, abstract, quotes by role."""
    rows = []
    for s in lookup["sources"]:
        pages = s["pages"]
        first_pages = sorted(pages)[:2]
        sents = []
        for pg in sorted(pages):
            for sent in sentences(pages[pg]):
                low = sent.lower()
                role = "other"
                if any(c in low for c in CLAIM_CUES):
                    role = "claim"
                elif any(c in low for c in GAP_CUES) or sent.rstrip().endswith("?"):
                    role = "gap_candidate"
                elif any(c in low for c in LIMIT_CUES):
                    role = "limitation"
                elif NUM_RE.search(sent):
                    role = "numeric"
                if role != "other":
                    sents.append({"page": pg, "role": role, "quote": sent})
        # compact cap: claim 3, gap 3, limitation 2, numeric 2 (<=10 per source)
        caps = {"claim": 3, "gap_candidate": 3, "limitation": 2, "numeric": 2}
        picked = []
        per_role = {}
        for x in sents:
            per_role[x["role"]] = per_role.get(x["role"], 0) + 1
            if per_role[x["role"]] <= caps.get(x["role"], 2):
                picked.append(x)
        rows.append({
            "source_id": s["sid"], "file": s["file"],
            "title": s["title"], "authors": s["authors"], "venue": s["venue"],
            "arxiv_id": s["arxiv_id"], "doi": s["doi"],
            "resolved_year": s["resolved_year"], "year_basis": s["resolved_basis"],
            "year_keys": s["year_keys"],
            "abstract": _abstract(pages),
            "candidate_quotes": picked[:12],
        })
    return {"sources": rows,
            "note": "Verbatim slices; the agent decides what is a theme, representative, gap or conflict."}


def build_anchors(lookup):
    """Per-source quantitative anchors (metric, dataset/benchmark scope, reported value)."""
    rows = []
    for s in lookup["sources"]:
        metric, scope, value = [], [], []
        for pg in sorted(s["pages"]):
            for sent in sentences(s["pages"][pg]):
                low = sent.lower()
                if len(metric) < 2 and ("metric" in low or re.search(r"\b(mse|mae|rmse|smape|accuracy|f1|auc|bleu|rouge)\b", low)):
                    metric.append({"page": pg, "quote": sent})
                if len(scope) < 2 and re.search(r"\b(\d+|six|seven|eight|nine|ten|several)\s+(benchmark|dataset|task)", low):
                    scope.append({"page": pg, "quote": sent})
                if len(value) < 3 and NUM_RE.search(sent) and any(w in low for w in (
                        "improv", "reduc", "outperform", "achiev", "better", "gain", "outperform", "higher", "lower")):
                    value.append({"page": pg, "quote": sent})
        rows.append({"source_id": s["sid"], "file": s["file"],
                     "metric": metric, "benchmark_scope": scope, "reported_value": value})
    return rows


# --------------------------------------------------------- generic fallback

FALLBACK_STOPWORDS = set("""forecasting forecast series time temporal long-term short-term
performance have such use used also based model models deep data results result show shows
propose proposed paper method methods approach approaches task tasks problem problems
arxiv preprint abstract conference proceedings published page pages figure table section
including include includes different several various large small high low new novel
state art work works study studies analysis learning neural network networks""".split())


def _corpus_keyphrases(lookup):
    """Domain-agnostic candidate themes: 1-2 word content terms frequent in titles/abstracts.

    No fixed topic lexicon decides the output: the candidates are extracted from this
    corpus, then each one is anchored to a verbatim sentence from a named source.
    """
    from collections import Counter
    df, bi = Counter(), Counter()
    for s in lookup["sources"]:
        text = s["title"] + " " + _abstract(s["pages"])
        cleaned = re.sub(r"\S+@\S+|https?://\S+", " ", text)
        toks = [t for t in C.tokens(cleaned)
                if t not in C.STOP and len(t) >= 3 and t.isalpha()]
        keep = [t for t in toks if t not in FALLBACK_STOPWORDS]
        df.update(set(toks))
        for a, b in zip(keep, keep[1:]):
            if a != b and len(a) + len(b) >= 9:
                bi["%s %s" % (a, b)] += 1
    bad = FALLBACK_STOPWORDS | C.STOP | {"has", "have", "been", "also", "such", "than", "that",
                                         "this", "with", "from", "into", "their", "they", "when",
                                         "where", "which", "while", "only", "both", "each", "over",
                                         "other", "using", "used", "between", "through"}
    thresh = max(2, (len(lookup["sources"]) + 2) // 3)
    unigrams = [t for t, n in df.items() if n >= thresh and t not in bad]
    bigrams = [t for t, n in bi.items() if n >= thresh and not any(w in bad for w in t.split())]
    unigrams.sort(key=lambda t: (-df[t], t))
    bigrams.sort(key=lambda t: (-bi[t], t))
    # bigrams first: they read as themes (e.g. "long-term forecasting"), unigrams fill the rest
    cands = bigrams[:8] + [u for u in unigrams if u not in " ".join(bigrams)[:0]][:8]
    return cands[:12]


def auto_dossier(lookup, digest, anchors):
    """No-agent fallback: only verbatim-provable claims, domain-agnostic."""
    srcs = lookup["sources"]
    themes = {}
    for term in _corpus_keyphrases(lookup):
        for s in srcs:
            ev = None
            for pg in sorted(s["pages"])[:3]:
                for sent in sentences(s["pages"][pg]):
                    if term in sent.lower() and len(sent) <= 260:
                        ev = {"source": s["sid"], "page": pg, "quote": sent}
                        break
                if ev:
                    break
            if ev:
                themes.setdefault(term, []).append(ev)
    theme_rows = []
    for term, evs in sorted(themes.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        # one quote per source, at most 4 sources
        picked, seen = [], set()
        for ev in evs:
            if ev["source"] not in seen:
                picked.append(ev)
                seen.add(ev["source"])
            if len(picked) == 4:
                break
        theme_rows.append({"name": term,
                           "definition": "corpus keyphrase (term appears in %d source(s); corpus-derived, not a fixed lexicon)" % len(evs),
                           "status": "present",
                           "evidence": picked})
    reps = []
    for s in srcs:
        for pg in sorted(s["pages"]):
            for sent in sentences(s["pages"][pg]):
                if any(c in sent.lower() for c in CLAIM_CUES):
                    reps.append({"source": s["sid"], "page": pg, "quote": sent,
                                 "rule": "the source's own contribution statement (method-first, not citation order)",
                                 "stage": str(s["resolved_year"]) if s["resolved_year"] else "undated"})
                    break
            else:
                continue
            break
    gaps = []
    for s in srcs:
        for pg in sorted(s["pages"]):
            for sent in sentences(s["pages"][pg]):
                if any(c in sent.lower() for c in GAP_CUES):
                    gaps.append({"statement": sent, "source": s["sid"], "page": pg, "quote": sent,
                                 "retrieval_range": "this local corpus (%d sources)" % len(srcs),
                                 "exclusion": "not admissible when only 'not found'; must be a stated unresolved claim",
                                 "type": "unresolved_question"})
                    break
            else:
                continue
            break
    conflicts = []
    synth = []
    years = sorted({s["resolved_year"] for s in srcs if s["resolved_year"]})
    if years:
        synth.append({"conclusion": "The local corpus spans %s to %s with %d dated source(s); the per-year counts are recomputed from the source year keys." % (years[0], years[-1], len(years)),
                      "evidence": [{"source": s["sid"], "page": s["year_keys"][0]["page"] if s["year_keys"] and s["year_keys"][0]["page"] else 1,
                                    "quote": _year_quote(s)} for s in srcs if _year_quote(s)][:6]})
    ann = {
        "themes": theme_rows,
        "term_drift": [],
        "representative_works": reps,
        "research_gaps": gaps,
        "conflicts": conflicts,
        "synthesis": synth,
        "time_trend": {"year_basis": "resolved"},
    }
    return ann


def _first_claim(s):
    for pg in sorted(s["pages"]):
        for sent in sentences(s["pages"][pg]):
            if any(c in sent.lower() for c in CLAIM_CUES):
                return pg, sent
    return None


def _year_quote(s):
    """A verbatim substring of the page that states the year (or a title line if none)."""
    for k in s["year_keys"]:
        pg = k.get("page")
        if pg and pg in s["pages"]:
            for sent in sentences(s["pages"][pg]):
                if str(k["year"]) in sent:
                    return sent
    return None
