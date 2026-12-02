#!/usr/bin/env python3
"""Classify a two-paper KG case, extract evidence-bound nodes, prefill result.json."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ALLOWED_STATUS = {"success", "partial", "undetermined", "refused"}
ENVELOPE = (
    "case_id",
    "status",
    "status_reason",
    "sources",
    "uncertainty",
    "change_records",
)
# Content: two independent papers, nodes/edges with source_id + paragraph_id +
# short quote, at least 3 executed queries, cross-paper merge/conflict records,
# result.json keeps original output_contract fields and case_id.
DEFAULT_FIELDS = (
    "papers",
    "entities",
    "relations",
    "alignment",
    "queries",
    "limits",
    "artifacts",
    "output_contract",
)
STOP = {
    "a", "an", "the", "and", "or", "of", "in", "on", "for", "to", "with", "by",
    "at", "from", "after", "under", "this", "that", "these", "those", "was",
    "were", "is", "are", "be", "been", "being", "we", "our", "which", "than",
    "into", "used", "using", "also", "only", "not", "but", "as", "its", "their",
    "the", "can", "may", "one", "same", "both", "each", "note", "example",
    "results", "result", "show", "shows", "indicate", "these results",
}


def evidence() -> str:
    return f"scripts/run.py:{sys._getframe(1).f_lineno}"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        value = case.get(key)
        if value:
            return str(value)
    return "unknown"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve(raw: str, input_root: Path) -> Path:
    path = Path(raw)
    if not path.is_absolute():
        path = (input_root / raw).resolve()
    return path


def listed_path(case: dict[str, Any], *keys: str) -> str | None:
    materials = case.get("materials") or case.get("material") or case.get("inputs") or {}
    bags = [case]
    if isinstance(materials, dict):
        bags.append(materials)
    for bag in bags:
        if not isinstance(bag, dict):
            continue
        for key in keys:
            value = bag.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def contract_fields(case: dict[str, Any]) -> list[str]:
    contract = case.get("output_contract") if isinstance(case, dict) else None
    names: list[str] = []
    if isinstance(contract, dict):
        raw = contract.get("required") or contract.get("fields") or list(contract.keys())
        if isinstance(raw, dict):
            raw = list(raw.keys())
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, str) and item.strip():
                    names.append(item.strip())
    seen: set[str] = set()
    ordered: list[str] = []
    for name in list(ENVELOPE) + list(DEFAULT_FIELDS) + names:
        if name not in seen:
            seen.add(name)
            ordered.append(name)
    return ordered


def short_quote(text: str, limit: int = 180) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def default_queries() -> list[str]:
    return [
        "两篇论文各自的标题、DOI 与作者是什么？请按论文分开列出。",
        "两篇论文中哪些术语看起来相同，但不应合并为同一个对象？",
        "各篇报告了哪些数值结果，分别对应什么条件？",
    ]


def queries_of(case: dict[str, Any], task_text: str | None) -> list[str]:
    found: list[str] = []
    raw = case.get("queries") or case.get("questions")
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str) and item.strip():
                found.append(item.strip())
            elif isinstance(item, dict):
                q = item.get("question") or item.get("query") or item.get("text")
                if isinstance(q, str) and q.strip():
                    found.append(q.strip())
    if not found and task_text:
        for line in task_text.splitlines():
            m = re.match(r"^\s*\d+[\.\)]\s+(\S.*)$", line)
            if m:
                found.append(m.group(1).strip())
    if len(found) < 3:
        for q in default_queries():
            if q not in found:
                found.append(q)
            if len(found) >= 3:
                break
    return found


def load_paragraphs(data: Any, default_source: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not isinstance(data, dict):
        return rows

    def add(src: str, para: dict[str, Any]) -> None:
        pid = para.get("paragraph_id") or para.get("id") or para.get("jats_id")
        text = para.get("text") or para.get("content") or ""
        if not pid or not str(text).strip():
            return
        rows.append(
            {
                "source_id": src,
                "paragraph_id": str(pid),
                "section": para.get("section") or para.get("sec") or "",
                "text": str(text),
            }
        )

    src = data.get("source_id") or data.get("paper_id") or default_source
    if isinstance(data.get("paragraphs"), list):
        for item in data["paragraphs"]:
            if isinstance(item, dict):
                add(str(item.get("source_id") or item.get("paper_id") or src or "unknown"), item)
    papers = data.get("papers") or data.get("documents")
    if isinstance(papers, list):
        for paper in papers:
            if not isinstance(paper, dict):
                continue
            ps = paper.get("source_id") or paper.get("paper_id") or src
            for item in paper.get("paragraphs") or []:
                if isinstance(item, dict):
                    add(str(item.get("source_id") or ps or "unknown"), item)
    return rows


def paper_meta(data: dict[str, Any], default_source: str) -> dict[str, Any]:
    source_id = str(data.get("source_id") or data.get("paper_id") or default_source)
    authors = data.get("authors") or []
    if isinstance(authors, str):
        authors = [authors]
    authors = [str(a) for a in authors if str(a).strip()]
    return {
        "source_id": source_id,
        "title": data.get("title"),
        "doi": data.get("doi"),
        "authors": authors,
        "license": data.get("license"),
        "sha256": data.get("sha256") or data.get("content_sha256"),
        "files": list(data.get("files") or []),
        "metadata_basis": "own-file",
    }


def classify(case: dict[str, Any], case_path: Path, input_root: Path, task_path: Path | None) -> dict[str, Any]:
    names = {
        "manifest": listed_path(case, "manifest", "corpus-manifest", "corpus_manifest")
        or "corpus-manifest.json",
        "material": listed_path(case, "material", "material_index", "materials_index")
        or "material.json",
        "primary": listed_path(case, "primary", "primary_material", "primary-material")
        or "primary-material.json",
        "secondary": listed_path(case, "secondary", "secondary_material", "secondary-material")
        or "secondary-material.json",
        "xml": listed_path(
            case,
            "secondary_publisher_xml",
            "secondary-publisher.xml",
            "secondary_xml",
            "publisher_xml",
        )
        or "secondary-publisher.xml",
    }
    paths = {key: resolve(raw, input_root) for key, raw in names.items()}
    found: list[str] = []
    missing: list[str] = []
    for key, path in paths.items():
        if path.is_file():
            found.append(str(path))
        else:
            # material.json and xml are optional helpers; record absence
            missing.append(f"{key}:{path}")

    papers: dict[str, dict[str, Any]] = {}
    paragraphs: list[dict[str, Any]] = []
    notes: list[str] = []

    if paths["manifest"].is_file():
        manifest = load_json(paths["manifest"])
        items = []
        if isinstance(manifest, dict):
            items = manifest.get("papers") or manifest.get("documents") or []
        if isinstance(items, list):
            for i, item in enumerate(items):
                if isinstance(item, dict):
                    meta = paper_meta(item, f"paper-{i+1}")
                    meta["metadata_basis"] = "corpus-manifest.json"
                    papers[meta["source_id"]] = meta

    for key, default_id in (("primary", "paper-1"), ("secondary", "paper-2")):
        path = paths[key]
        if not path.is_file():
            continue
        data = load_json(path)
        if not isinstance(data, dict):
            notes.append(f"{key} is not a JSON object")
            continue
        meta = paper_meta(data, default_id)
        existing = papers.get(meta["source_id"], {})
        # Per-paper file wins over root-like fields for that paper only.
        merged = {**existing, **{k: v for k, v in meta.items() if v}}
        merged["source_id"] = meta["source_id"]
        merged["metadata_basis"] = (
            f"{existing.get('metadata_basis')}; {path.name}" if existing else path.name
        )
        if path.name not in (merged.get("files") or []):
            merged["files"] = list(merged.get("files") or []) + [path.name]
        try:
            merged["file_sha256"] = sha256_file(path)
        except OSError:
            pass
        papers[meta["source_id"]] = merged
        paragraphs.extend(load_paragraphs(data, meta["source_id"]))

    if paths["material"].is_file():
        material = load_json(paths["material"])
        extra = load_paragraphs(material, None)
        seen = {(p["source_id"], p["paragraph_id"]) for p in paragraphs}
        for row in extra:
            key = (row["source_id"], row["paragraph_id"])
            if key not in seen:
                paragraphs.append(row)
                seen.add(key)
                notes.append(
                    f"material.json added paragraph {row['source_id']}:{row['paragraph_id']} not present in per-paper files"
                )
        # Root DOI/title/authors on the aggregate index belong to paper 1 only.
        if isinstance(material, dict):
            first_id = next(iter(papers), "paper-1")
            root_fields = {k: material.get(k) for k in ("doi", "title", "authors") if material.get(k)}
            if root_fields:
                notes.append(
                    "Root DOI/title/authors on material.json belong to the first paper only and were not applied to other papers."
                )
                if first_id in papers:
                    for k, v in root_fields.items():
                        if not papers[first_id].get(k):
                            papers[first_id][k] = v

    # If case root has DOI/title/authors, same rule: paper 1 only.
    root_fields = {k: case.get(k) for k in ("doi", "title", "authors") if case.get(k)}
    if root_fields:
        notes.append(
            "Root DOI/title/authors on case.json belong to the first paper only and were not applied to other papers."
        )
        first_id = next(iter(papers), "paper-1")
        if first_id in papers:
            for k, v in root_fields.items():
                if not papers[first_id].get(k):
                    papers[first_id][k] = v

    xml_check: dict[str, Any] = {"present": paths["xml"].is_file(), "matches": [], "mismatches": [], "xml_only": []}
    if paths["xml"].is_file():
        xml_check.update(check_publisher_xml(paths["xml"], paragraphs))

    # Stable paper order: manifest order, else paper-1 then others.
    ordered = list(papers.values())
    for p in paragraphs:
        if p["source_id"] not in papers:
            papers[p["source_id"]] = {
                "source_id": p["source_id"],
                "title": None,
                "doi": None,
                "authors": [],
                "license": None,
                "files": [],
                "metadata_basis": "paragraph-index-only",
            }
            ordered.append(papers[p["source_id"]])

    for meta in ordered:
        count = sum(1 for p in paragraphs if p["source_id"] == meta["source_id"])
        meta["paragraph_count"] = count

    return {
        "case_path": str(case_path),
        "input_root": str(input_root),
        "task_path": str(task_path) if task_path and task_path.is_file() else None,
        "files_found": found,
        "files_missing": missing,
        "papers": ordered,
        "paragraphs": paragraphs,
        "xml_check": xml_check,
        "notes": notes,
        "position_kind": "jats_paragraph_id",
        "position_note": "Locations are organizer JATS paragraph IDs, not PDF page numbers. This package has no PDF pages.",
        "evidence": evidence(),
    }


def local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def check_publisher_xml(path: Path, paragraphs: list[dict[str, Any]]) -> dict[str, Any]:
    matches: list[str] = []
    mismatches: list[dict[str, Any]] = []
    xml_only: list[str] = []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        return {
            "present": True,
            "parse_error": str(exc),
            "matches": matches,
            "mismatches": mismatches,
            "xml_only": xml_only,
        }

    xml_paras: dict[str, str] = {}
    for elem in root.iter():
        if local_name(elem.tag) != "p":
            continue
        pid = elem.get("id") or elem.get("paragraph_id")
        text = "".join(elem.itertext()).strip()
        if pid and text:
            xml_paras[str(pid)] = re.sub(r"\s+", " ", text)

    index = {(p["source_id"], p["paragraph_id"]): p for p in paragraphs}
    # XML is for checking the second paper; compare by paragraph_id.
    by_pid = {}
    for p in paragraphs:
        by_pid.setdefault(p["paragraph_id"], []).append(p)
    for pid, text in xml_paras.items():
        candidates = by_pid.get(pid, [])
        if not candidates:
            xml_only.append(pid)
            continue
        for row in candidates:
            expect = re.sub(r"\s+", " ", row["text"]).strip()
            if expect == text:
                matches.append(f"{row['source_id']}:{pid}")
            else:
                mismatches.append(
                    {
                        "source_id": row["source_id"],
                        "paragraph_id": pid,
                        "note": "secondary-publisher.xml text differs from the JSON paragraph; JSON text is used for the graph.",
                    }
                )
    return {
        "present": True,
        "matches": matches,
        "mismatches": mismatches,
        "xml_only": xml_only,
        "xml_paragraphs": len(xml_paras),
        "role": "checking file for the second paper, not a third paper",
    }


ABBREV_RE = re.compile(
    r"(?P<full>[A-Za-z][A-Za-z0-9\-]*(?:[ /][A-Za-z][A-Za-z0-9\-]*){0,6})\s+\((?P<abbr>[A-Z][A-Za-z0-9\-]{1,12})\)"
)
TECH_RE = re.compile(
    r"\b("
    r"[A-Z][A-Za-z0-9\-]*(?:[A-Z][A-Za-z0-9\-]*)+"  # camel / acronyms XRD, UV-Vis
    r"|[A-Z]{2,}"  # PCE, AC, XRD
    r"|[A-Za-z]+\d+[A-Za-z0-9\-]*"  # TiO2-like
    r"|[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+"  # Title Case phrases
    r")\b"
)
def iter_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.;])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def extract(classified: dict[str, Any]) -> dict[str, Any]:
    entities: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    n = 0

    def add_entity(**kwargs: Any) -> str:
        nonlocal n
        n += 1
        eid = kwargs.pop("id", None) or f"e{n}"
        rec = {"id": eid, **kwargs}
        entities.append(rec)
        return eid

    def add_rel(**kwargs: Any) -> str:
        nonlocal n
        n += 1
        rid = kwargs.pop("id", None) or f"r{n}"
        rec = {"id": rid, **kwargs}
        relations.append(rec)
        return rid

    def add_source(source_id: str, paragraph_id: str | None, quote: str, kind: str) -> dict[str, Any]:
        rec = {
            "source_id": source_id,
            "paragraph_id": paragraph_id,
            "quote": quote,
            "locator_kind": "jats_paragraph_id" if paragraph_id else "document_metadata",
            "kind": kind,
            "evidence": evidence(),
        }
        sources.append(rec)
        return rec

    paper_ids: dict[str, str] = {}
    for paper in classified["papers"]:
        sid = paper["source_id"]
        title = paper.get("title") or sid
        quote = str(title)
        ev = add_source(sid, None, quote, "paper-metadata")
        pid = add_entity(
            type="paper",
            label=title,
            source_id=sid,
            doi=paper.get("doi"),
            authors=list(paper.get("authors") or []),
            paragraph_id=None,
            quote=quote,
            evidence=ev["evidence"],
        )
        paper_ids[sid] = pid
        for author in paper.get("authors") or []:
            ev = add_source(sid, None, str(author), "author-metadata")
            aid = add_entity(
                type="researcher",
                label=str(author),
                source_id=sid,
                paragraph_id=None,
                quote=str(author),
                evidence=ev["evidence"],
                note="Author taken from this paper's own metadata, not from another paper's root fields.",
            )
            add_rel(
                type="authored",
                source=aid,
                target=pid,
                direction="researcher->paper",
                source_id=sid,
                paragraph_id=None,
                quote=str(author),
                evidence=ev["evidence"],
                evidence_strength="metadata",
            )

    # Mention and metric extraction, paper-scoped.
    mention_index: dict[tuple[str, str], str] = {}
    for para in classified["paragraphs"]:
        sid = para["source_id"]
        pid = para["paragraph_id"]
        text = para["text"]
        seen_here: set[str] = set()

        def mention(label: str, typ: str, quote: str) -> str | None:
            norm = re.sub(r"\s+", " ", label).strip()
            if len(norm) < 2:
                return None
            key_norm = norm.casefold()
            if key_norm in seen_here:
                return mention_index.get((sid, key_norm))
            if key_norm in STOP:
                return None
            seen_here.add(key_norm)
            ev = add_source(sid, pid, short_quote(quote), "paragraph")
            existing = mention_index.get((sid, key_norm))
            if existing:
                return existing
            eid = add_entity(
                type=typ,
                label=norm,
                source_id=sid,
                paragraph_id=pid,
                quote=short_quote(quote),
                section=para.get("section") or "",
                evidence=ev["evidence"],
            )
            mention_index[(sid, key_norm)] = eid
            paper_ent = paper_ids.get(sid)
            if paper_ent:
                add_rel(
                    type="appears_in",
                    source=eid,
                    target=paper_ent,
                    direction="mention->paper",
                    source_id=sid,
                    paragraph_id=pid,
                    quote=short_quote(quote),
                    evidence=ev["evidence"],
                    evidence_strength="direct_quote",
                )
            return eid

        for m in ABBREV_RE.finditer(text):
            words = m.group("full").strip().split()
            cut = 0
            for i, word in enumerate(words):
                if word.casefold() in STOP:
                    cut = i + 1
            words = words[cut:] or words[-3:]
            full = " ".join(words).strip()
            abbr = m.group("abbr").strip()
            quote = f"{full} ({abbr})" if full else m.group(0)
            mention(full, "mention", quote)
            mention(abbr, "mention", quote)
            # Alias only within the same paper and the same paragraph quote.
            a = mention_index.get((sid, full.casefold()))
            b = mention_index.get((sid, abbr.casefold()))
            if a and b and a != b:
                add_rel(
                    type="alias_in_same_paper",
                    source=a,
                    target=b,
                    direction="full->abbr",
                    source_id=sid,
                    paragraph_id=pid,
                    quote=short_quote(quote),
                    evidence=evidence(),
                    evidence_strength="same-paragraph definition",
                    note="Within-paper abbreviation only. Not a cross-paper merge.",
                )
        for m in TECH_RE.finditer(text):
            tok = m.group(0)
            if tok.casefold() in STOP:
                continue
            mention(tok, "mention", tok)

        for sent in iter_sentences(text):
            if re.search(r"\d", sent):
                ev = add_source(sid, pid, short_quote(sent), "numeric-sentence")
                mid = add_entity(
                    type="metric",
                    label=short_quote(sent, 80),
                    source_id=sid,
                    paragraph_id=pid,
                    quote=short_quote(sent),
                    section=para.get("section") or "",
                    evidence=ev["evidence"],
                    type_status="draft",
                    note="Typed as metric because the sentence contains a number; type is draft.",
                )
                paper_ent = paper_ids.get(sid)
                if paper_ent:
                    add_rel(
                        type="reports",
                        source=paper_ent,
                        target=mid,
                        direction="paper->metric",
                        source_id=sid,
                        paragraph_id=pid,
                        quote=short_quote(sent),
                        evidence=ev["evidence"],
                        evidence_strength="direct_quote",
                    )
                # Explicit "outperformed" comparison in the same sentence, same paper only.
                if re.search(r"outperformed", sent, re.I):
                    add_rel(
                        type="outperformed",
                        source=mid,
                        target=paper_ent or mid,
                        direction="stated-in-sentence",
                        source_id=sid,
                        paragraph_id=pid,
                        quote=short_quote(sent),
                        evidence=ev["evidence"],
                        evidence_strength="direct_quote",
                        note="Comparison kept inside this paper. Numeric results were not combined across papers.",
                    )

    # Cross-paper same surface form: keep apart.
    by_norm: dict[str, list[dict[str, Any]]] = {}
    for ent in entities:
        if ent.get("type") not in {"mention", "metric"}:
            continue
        if not ent.get("label"):
            continue
        by_norm.setdefault(str(ent["label"]).casefold(), []).append(ent)

    kept_apart: list[dict[str, Any]] = []
    merges: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for norm, group in by_norm.items():
        if len({e.get("type") for e in group}) == 1 and all(e.get("type") == "metric" for e in group):
            # Numeric sentences are paper-specific claims; skip generic grouping unless labels match exactly and sources differ.
            pass
        sources_here = {e.get("source_id") for e in group}
        if len(sources_here) < 2:
            continue
        # Mentions with the same surface form in two papers stay distinct.
        if group[0].get("type") != "mention":
            continue
        ids = [e["id"] for e in group]
        rec = {
            "term": group[0]["label"],
            "entities": ids,
            "source_ids": sorted(sources_here),
            "decision": "kept_apart",
            "reason": "相同通用方法/材料术语不代表两篇使用了相同物理样品、模型实例、数据集或实验条件。",
            "evidence": [ {"source_id": e.get("source_id"), "paragraph_id": e.get("paragraph_id"), "quote": e.get("quote")} for e in group ],
        }
        kept_apart.append(rec)
        # Record an explicit non-merge edge between the first node of each paper.
        first_by_src: dict[str, str] = {}
        for e in group:
            first_by_src.setdefault(str(e.get("source_id")), e["id"])
        srcs = list(first_by_src)
        if len(srcs) >= 2:
            add_rel(
                type="same_term_not_merged",
                source=first_by_src[srcs[0]],
                target=first_by_src[srcs[1]],
                direction="undirected",
                source_id=None,
                paragraph_id=None,
                quote=group[0]["label"],
                evidence=evidence(),
                evidence_strength="surface-form coincidence",
                note=rec["reason"],
            )

    for rel in relations:
        if rel.get("type") == "alias_in_same_paper":
            merges.append(
                {
                    "source": rel.get("source"),
                    "target": rel.get("target"),
                    "source_id": rel.get("source_id"),
                    "paragraph_id": rel.get("paragraph_id"),
                    "quote": rel.get("quote"),
                    "scope": "within-paper abbreviation defined in the same paragraph",
                    "note": "No cross-paper merge.",
                }
            )

    return {
        "entities": entities,
        "relations": relations,
        "sources": sources,
        "alignment": {
            "merges": merges,
            "kept_apart": kept_apart,
            "conflicts": conflicts,
        },
        "evidence": evidence(),
    }


def unique_merges(merges: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for item in merges:
        key = str(item.get("entity") or (item.get("source"), item.get("target"), item.get("source_id")))
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def answer_queries(
    questions: list[str],
    papers: list[dict[str, Any]],
    extracted: dict[str, Any],
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    kept = extracted["alignment"]["kept_apart"]
    metrics = [e for e in extracted["entities"] if e.get("type") == "metric"]
    mentions = [e for e in extracted["entities"] if e.get("type") == "mention"]
    researchers = [e for e in extracted["entities"] if e.get("type") == "researcher"]

    for i, question in enumerate(questions, start=1):
        qn = question.casefold()
        rec: dict[str, Any] = {
            "id": f"q{i}",
            "question": question,
            "status": "answered",
            "answer": "",
            "subgraph": {"nodes": [], "edges": []},
            "evidence": [],
            "notes": [],
        }
        if any(k in qn for k in ("标题", "doi", "作者", "title", "author", "metadata")):
            lines = []
            node_ids = []
            for p in papers:
                lines.append(
                    f"{p['source_id']}: title={p.get('title')!s}; doi={p.get('doi')!s}; authors={', '.join(p.get('authors') or []) or 'not reported'}."
                )
                node_ids.extend(
                    e["id"]
                    for e in extracted["entities"]
                    if e.get("source_id") == p["source_id"] and e.get("type") in {"paper", "researcher"}
                )
                rec["evidence"].append(
                    {
                        "source_id": p["source_id"],
                        "paragraph_id": None,
                        "quote": p.get("title") or p["source_id"],
                        "locator_kind": "document_metadata",
                    }
                )
            rec["answer"] = " ".join(lines) + " 第一篇的元数据没有套用到第二篇。"
            rec["subgraph"]["nodes"] = node_ids
            rec["notes"].append("Metadata taken from each paper's own file / manifest entry.")
        elif any(k in qn for k in ("不应合并", "同名", "别名", "冲突", "相同", "kept apart", "merge", "术语")):
            if not kept:
                rec["status"] = "not_reported"
                rec["answer"] = "本夹具抽取结果里，没有找到跨篇相同表面形式且需要记录为不得合并的术语。"
            else:
                bits = []
                ev = []
                node_ids = []
                for item in kept:
                    bits.append(
                        f"「{item['term']}」出现在 {', '.join(item['source_ids'])}，决定 kept_apart：{item['reason']}"
                    )
                    ev.extend(item["evidence"])
                    node_ids.extend(item["entities"])
                rec["answer"] = "；".join(bits)
                rec["evidence"] = ev
                rec["subgraph"]["nodes"] = node_ids
                rec["subgraph"]["edges"] = [
                    r["id"]
                    for r in extracted["relations"]
                    if r.get("type") == "same_term_not_merged"
                ]
        elif any(k in qn for k in ("数值", "效率", "转化率", "指标", "pce", "efficiency", "条件")):
            if not metrics:
                rec["status"] = "not_reported"
                rec["answer"] = "未从段落中抽出含数字的句子。"
            else:
                bits = []
                ev = []
                for m in metrics:
                    bits.append(
                        f"{m['source_id']}:{m.get('paragraph_id')}: {m.get('quote')}"
                    )
                    ev.append(
                        {
                            "source_id": m.get("source_id"),
                            "paragraph_id": m.get("paragraph_id"),
                            "quote": m.get("quote"),
                            "locator_kind": "jats_paragraph_id",
                        }
                    )
                rec["answer"] = "各数值句子均留在各自论文内，未跨篇合并条件或结果。 " + " / ".join(bits)
                rec["evidence"] = ev
                rec["subgraph"]["nodes"] = [m["id"] for m in metrics]
        else:
            # Keyword overlap against mentions and quotes.
            tokens = [t for t in re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", qn) if len(t) >= 2 and t not in STOP]
            hits = []
            for e in extracted["entities"]:
                blob = " ".join(str(e.get(k) or "") for k in ("label", "quote")).casefold()
                if tokens and any(t in blob for t in tokens):
                    hits.append(e)
            if not hits:
                rec["status"] = "undetermined"
                rec["answer"] = "骨架未对这个问题做方向性抽取；图中没有与问句关键词直接重叠的节点。"
                rec["notes"].append("Not reported as a fact. A later pass can extend extraction.")
            else:
                rec["answer"] = "；".join(
                    f"{e.get('source_id')}:{e.get('paragraph_id')}:{e.get('label')}" for e in hits[:12]
                )
                rec["subgraph"]["nodes"] = [e["id"] for e in hits[:12]]
                rec["evidence"] = [
                    {
                        "source_id": e.get("source_id"),
                        "paragraph_id": e.get("paragraph_id"),
                        "quote": e.get("quote"),
                        "locator_kind": "jats_paragraph_id" if e.get("paragraph_id") else "document_metadata",
                    }
                    for e in hits[:12]
                ]
        results.append(rec)
    return results


def prefill(
    case: dict[str, Any],
    classified: dict[str, Any],
    extracted: dict[str, Any],
    query_rows: list[dict[str, Any]],
    output_dir: Path,
) -> dict[str, Any]:
    fields = contract_fields(case)
    papers = classified["papers"]
    extracted["alignment"]["merges"] = unique_merges(extracted.get("alignment", {}).get("merges") or [])
    graph_path = output_dir / "graph.json"
    graph_doc = {
        "format": "literature-knowledge-graph-export/v0",
        "note": "Readable graph export. Nodes stay paper-scoped. Cross-paper same terms are kept apart.",
        "position_kind": "jats_paragraph_id",
        "nodes": extracted["entities"],
        "edges": extracted["relations"],
        "alignment": extracted["alignment"],
    }
    write_json(graph_path, graph_doc)

    missing_papers = []
    if not any(p["source_id"] for p in papers):
        missing_papers.append("no papers loaded")
    # Expect two papers per the content revision.
    if len(papers) < 2:
        missing_papers.append(f"loaded {len(papers)} paper(s); content asks for two independent papers")

    xml = classified.get("xml_check") or {}
    uncertainty: list[dict[str, Any]] = []
    limits: list[str] = [
        "This skeleton does not run a full named-entity or relation model. Entity types other than paper, researcher, mention, and draft metric are not assigned.",
        "Cross-paper terms with the same surface form are kept apart. Aliases are merged only inside one paper when a full name and abbreviation are defined in the same paragraph.",
        "Numeric results and experimental conditions are not combined across papers.",
        "Locations are JATS paragraph IDs, not PDF page numbers. No PDF page was invented.",
        "Images, supplements, and underlying experimental data are not in this package and were not inferred.",
    ]
    for note in classified.get("notes") or []:
        uncertainty.append({"item": "input", "note": note})
    if xml.get("mismatches"):
        uncertainty.append({"item": "xml_check", "note": "secondary-publisher.xml differs from JSON paragraphs", "details": xml["mismatches"]})
    if xml.get("xml_only"):
        uncertainty.append(
            {
                "item": "xml_only_paragraphs",
                "note": "Paragraph IDs present only in secondary-publisher.xml were not turned into graph evidence.",
                "ids": xml["xml_only"],
            }
        )
    if xml.get("parse_error"):
        uncertainty.append({"item": "xml_parse", "note": xml["parse_error"]})

    status = "partial"
    reason = (
        "Wrote an evidence-bound graph from the two supplied papers, executed at least three queries, "
        "and recorded cross-paper terms as kept apart. Status is partial because entity typing and "
        "relation coverage are limited to mechanical patterns."
    )
    if not classified["paragraphs"]:
        status = "undetermined"
        reason = "No body paragraphs were loaded from primary-material.json, secondary-material.json, or material.json."
    if not papers:
        status = "refused" if not (Path(classified["case_path"]).is_file()) else "undetermined"
        reason = "No paper records were loaded."
    if missing_papers and classified["paragraphs"]:
        uncertainty.append({"item": "corpus", "note": "; ".join(missing_papers)})

    answered = [q for q in query_rows if q.get("status") == "answered"]
    if len(query_rows) < 3:
        uncertainty.append({"item": "queries", "note": "Fewer than 3 queries were available after defaults."})

    payload: dict[str, Any] = {
        "case_id": case_id_of(case),
        "status": status,
        "status_reason": reason,
        "papers": papers,
        "entities": extracted["entities"],
        "relations": extracted["relations"],
        "alignment": extracted["alignment"],
        "queries": query_rows,
        "sources": extracted["sources"],
        "uncertainty": uncertainty,
        "change_records": [
            {"step": "classify", "papers": len(papers), "paragraphs": len(classified["paragraphs"]), "evidence": classified.get("evidence")},
            {"step": "extract", "entities": len(extracted["entities"]), "relations": len(extracted["relations"]), "kept_apart": len(extracted["alignment"]["kept_apart"]), "evidence": extracted.get("evidence")},
            {"step": "queries", "count": len(query_rows), "answered": len(answered), "evidence": evidence()},
        ],
        "limits": limits,
        "artifacts": {
            "result": "result.json",
            "graph": str(graph_path.name),
        },
        "output_contract": {
            "basis": "live case.json output_contract, else this topic's Harbor contract fields",
            "required_fields": fields,
            "echo": case.get("output_contract"),
        },
        "graph": {
            "node_count": len(extracted["entities"]),
            "edge_count": len(extracted["relations"]),
            "export": graph_path.name,
            "position_kind": "jats_paragraph_id",
        },
        "xml_check": xml,
        "position_kind": classified.get("position_kind"),
        "position_note": classified.get("position_note"),
    }

    # Prefill any extra contract field names as explicit draft objects, never FILL.
    for name in fields:
        if name not in payload:
            payload[name] = {
                "status": "draft",
                "note": f"Field {name!r} is listed on output_contract but was not determined by this skeleton.",
            }
    return payload


def verify(result: dict[str, Any], fields: list[str]) -> list[str]:
    errors: list[str] = []
    if result.get("status") not in ALLOWED_STATUS:
        errors.append(f"invalid status {result.get('status')!r}")
    if not result.get("case_id"):
        errors.append("missing case_id")
    for name in fields:
        if name not in result:
            errors.append(f"missing field {name}")
    queries = result.get("queries")
    if not isinstance(queries, list) or len(queries) < 3:
        errors.append("queries must contain at least 3 executed items")
    if not isinstance(result.get("entities"), list):
        errors.append("entities must be a list")
    if not isinstance(result.get("relations"), list):
        errors.append("relations must be a list")
    # Every substantial node/edge (mention, metric, relation with paragraph) should have source_id and quote.
    for e in result.get("entities") or []:
        if e.get("type") in {"mention", "metric"}:
            if not e.get("source_id") or not e.get("paragraph_id") or not e.get("quote"):
                errors.append(f"entity {e.get('id')} missing source_id/paragraph_id/quote")
                break
    try:
        json.dumps(result)
    except TypeError as exc:
        errors.append(f"result is not JSON-serializable: {exc}")
    return errors


def empty_payload(case_id: str, classified: dict[str, Any], input_root: Path) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "status": "undetermined",
        "status_reason": "not started",
        "papers": classified.get("papers") or [],
        "entities": [],
        "relations": [],
        "alignment": {"merges": [], "kept_apart": [], "conflicts": []},
        "queries": [],
        "sources": [],
        "uncertainty": [],
        "change_records": [],
        "limits": [],
        "artifacts": {},
        "output_contract": {},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build an evidence-bound literature KG skeleton.")
    parser.add_argument("--case", default="/input/case.json")
    parser.add_argument("--input-root", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output/result.json")
    args = parser.parse_args()

    case_path = Path(args.case)
    input_root = Path(args.input_root)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)

    if not case_path.is_file():
        alt = input_root / "case.json"
        if alt.is_file():
            case_path = alt
        else:
            classified = {
                "case_path": str(case_path),
                "papers": [],
                "paragraphs": [],
                "notes": [],
                "xml_check": {"present": False},
                "evidence": evidence(),
                "position_kind": "jats_paragraph_id",
                "position_note": "Locations are organizer JATS paragraph IDs, not PDF page numbers.",
            }
            payload = empty_payload("unknown", classified, input_root)
            payload["status"] = "refused"
            payload["status_reason"] = f"case.json not found: {case_path}"
            payload["uncertainty"].append({"item": "missing", "note": str(case_path)})
            payload["queries"] = [
                {"id": f"q{i}", "question": q, "status": "failed", "answer": "case.json missing"}
                for i, q in enumerate(default_queries(), start=1)
            ]
            payload["limits"] = ["No case.json, so no graph was built."]
            payload["change_records"].append({"step": "classify", "errors": ["case.json missing"], "evidence": evidence()})
            write_json(output, payload)
            return 0

    case = load_json(case_path)
    if not isinstance(case, dict):
        raise SystemExit("case.json must be an object")

    task_path = input_root / "task.md"
    task_text = task_path.read_text(encoding="utf-8") if task_path.is_file() else None
    classified = classify(case, case_path, input_root, task_path if task_path.is_file() else None)
    write_json(work / "classification.json", {k: v for k, v in classified.items() if k != "paragraphs"} | {
        "paragraph_count": len(classified["paragraphs"])
    })

    extracted = extract(classified)
    questions = queries_of(case, task_text)
    query_rows = answer_queries(questions, classified["papers"], extracted)
    result = prefill(case, classified, extracted, query_rows, output.parent)
    fields = contract_fields(case)
    errors = verify(result, fields)
    result["change_records"].append({"step": "verify", "errors": errors, "evidence": evidence()})
    if errors:
        result["uncertainty"].append({"item": "delivery", "note": "; ".join(errors)})
        if result["status"] == "success":
            result["status"] = "partial"
        if result["status"] == "partial":
            result["status_reason"] = result["status_reason"] + " Delivery checks: " + "; ".join(errors)
    write_json(output, result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
