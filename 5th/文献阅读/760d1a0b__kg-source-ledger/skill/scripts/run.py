#!/usr/bin/env python3
"""Upstream source ledger for a two-paper literature knowledge graph.

Every substantial node and edge is a mention that actually appears in one
paper, bound to source_id, JATS paragraph_id, and a short exact quote.
Root DOI/title/authors apply only to the first paper. material.json is an
index, not a third paper. This skill does not merge entities across papers.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

ABBR_RE = re.compile(
    r"(?P<full>[A-Za-z][A-Za-z0-9 \-]{2,70}?)\s+\((?P<abbr>[A-Z][A-Z0-9\-]{1,12})\)"
)
NUM_RE = re.compile(
    r"(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>%|mmol/g/h|mmol g-1 h-1|°C| C\b|K\b|nm\b|eV\b)",
    re.I,
)
CITE_RE = re.compile(
    r"\b(previous reports?|described by|reported by|according to|cited)\b",
    re.I,
)
USE_RE = re.compile(
    r"\b(used|using|characterized by|measured by|studied|employed)\b",
    re.I,
)
GENERIC = {
    "xrd", "x-ray diffraction", "tem", "sem", "tio2", "pce", "phe",
    "perovskite", "dft", "xps",
}


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def quote_of(text: str, needle: str, limit: int = 160) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    idx = text.lower().find(needle.lower()) if needle else -1
    if idx < 0:
        snippet = text[:limit]
        return snippet if len(text) <= limit else snippet.rstrip() + "…"
    start = max(0, idx - 40)
    end = min(len(text), idx + len(needle) + 80)
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "…" + snippet
    if end < len(text):
        snippet = snippet + "…"
    return snippet[:limit]


def contract_names(case: dict[str, Any]) -> list[str]:
    names = [
        "case_id", "status", "status_reason", "papers", "entities", "relations",
        "alignment", "queries", "sources", "uncertainty", "change_records",
        "limits", "artifacts", "output_contract",
    ]
    oc = case.get("output_contract")
    extra: list[str] = []
    if isinstance(oc, list):
        extra = [str(x) for x in oc if isinstance(x, str)]
    elif isinstance(oc, dict):
        raw = oc.get("required") or oc.get("fields") or list(oc.keys())
        if isinstance(raw, list):
            extra = [str(x) for x in raw if isinstance(x, str)]
    for name in extra:
        if name and name not in names:
            names.append(name)
    return names


def listed(case: dict[str, Any], *keys: str) -> str | None:
    bags: list[Any] = [case]
    for key in ("materials", "material", "inputs"):
        if isinstance(case.get(key), dict):
            bags.append(case[key])
    for bag in bags:
        if not isinstance(bag, dict):
            continue
        for key in keys:
            value = bag.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def resolve(raw: str, root: Path) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else (root / raw)


def paragraphs_from(data: Any, default_source: str | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not isinstance(data, dict):
        return rows

    def add(src: str, para: dict[str, Any]) -> None:
        pid = para.get("paragraph_id") or para.get("id") or para.get("jats_id")
        text = para.get("text") or para.get("content") or ""
        if pid and str(text).strip():
            rows.append({
                "source_id": src,
                "paragraph_id": str(pid),
                "section": str(para.get("section") or para.get("sec") or ""),
                "text": str(text),
            })

    src = str(data.get("source_id") or data.get("paper_id") or default_source or "unknown")
    if isinstance(data.get("paragraphs"), list):
        for item in data["paragraphs"]:
            if isinstance(item, dict):
                add(str(item.get("source_id") or item.get("paper_id") or src), item)
    for paper in data.get("papers") or data.get("documents") or []:
        if not isinstance(paper, dict):
            continue
        ps = str(paper.get("source_id") or paper.get("paper_id") or src)
        for item in paper.get("paragraphs") or []:
            if isinstance(item, dict):
                add(str(item.get("source_id") or ps), item)
    return rows


def paper_meta(data: dict[str, Any], default_source: str) -> dict[str, Any]:
    authors = data.get("authors") or []
    if isinstance(authors, str):
        authors = [authors]
    return {
        "source_id": str(data.get("source_id") or data.get("paper_id") or default_source),
        "title": data.get("title"),
        "doi": data.get("doi"),
        "authors": [str(a) for a in authors if str(a).strip()],
        "license": data.get("license"),
    }


def xml_paragraphs(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return out
    for elem in root.iter():
        tag = elem.tag.split("}", 1)[-1]
        if tag != "p":
            continue
        pid = elem.get("id") or elem.get("paragraph_id")
        text = re.sub(r"\s+", " ", "".join(elem.itertext())).strip()
        if pid and text:
            out[str(pid)] = text
    return out


def inventory(case: dict[str, Any], input_root: Path) -> dict[str, Any]:
    names = {
        "manifest": listed(case, "manifest", "corpus-manifest", "corpus_manifest") or "corpus-manifest.json",
        "material": listed(case, "material", "material_index") or "material.json",
        "primary": listed(case, "primary", "primary_material", "primary-material") or "primary-material.json",
        "secondary": listed(case, "secondary", "secondary_material", "secondary-material") or "secondary-material.json",
        "xml": listed(case, "secondary_publisher_xml", "secondary-publisher.xml", "publisher_xml") or "secondary-publisher.xml",
    }
    paths = {k: resolve(v, input_root) for k, v in names.items()}
    papers: dict[str, dict[str, Any]] = {}
    paragraphs: list[dict[str, Any]] = []
    notes: list[str] = []
    missing: list[str] = []

    if paths["manifest"].is_file():
        manifest = load_json(paths["manifest"])
        items = []
        if isinstance(manifest, dict):
            items = manifest.get("papers") or manifest.get("documents") or []
        for i, item in enumerate(items if isinstance(items, list) else []):
            if isinstance(item, dict):
                meta = paper_meta(item, f"paper-{i+1}")
                meta["metadata_basis"] = "corpus-manifest.json"
                papers[meta["source_id"]] = meta
    else:
        missing.append("corpus-manifest.json")

    for key, default_id in (("primary", "paper-1"), ("secondary", "paper-2")):
        path = paths[key]
        if not path.is_file():
            missing.append(path.name)
            continue
        data = load_json(path)
        if not isinstance(data, dict):
            notes.append(f"{path.name} is not a JSON object")
            continue
        meta = paper_meta(data, default_id)
        existing = papers.get(meta["source_id"], {})
        merged = {**existing, **{k: v for k, v in meta.items() if v}}
        merged["metadata_basis"] = path.name
        papers[meta["source_id"]] = merged
        paragraphs.extend(paragraphs_from(data, meta["source_id"]))

    if paths["material"].is_file():
        material = load_json(paths["material"])
        seen = {(p["source_id"], p["paragraph_id"]) for p in paragraphs}
        for row in paragraphs_from(material, None):
            key = (row["source_id"], row["paragraph_id"])
            if key not in seen:
                paragraphs.append(row)
                seen.add(key)
        if isinstance(material, dict) and any(material.get(k) for k in ("doi", "title", "authors")):
            notes.append("Root DOI/title/authors on material.json belong to the first paper only.")
            first_id = next(iter(papers), None)
            if first_id:
                for k in ("doi", "title", "authors"):
                    if material.get(k) and not papers[first_id].get(k):
                        papers[first_id][k] = material[k]
    else:
        notes.append("material.json absent; per-paper files used as the paragraph source.")

    if any(case.get(k) for k in ("doi", "title", "authors")):
        notes.append("Root DOI/title/authors on case.json belong to the first paper only.")
        first_id = next(iter(papers), None)
        if first_id:
            for k in ("doi", "title", "authors"):
                if case.get(k) and not papers[first_id].get(k):
                    papers[first_id][k] = case[k]

    xml_check = {"present": paths["xml"].is_file(), "matches": [], "mismatches": []}
    if paths["xml"].is_file():
        xml_map = xml_paragraphs(paths["xml"])
        by_pid = {}
        for row in paragraphs:
            by_pid.setdefault(row["paragraph_id"], []).append(row)
        for pid, text in xml_map.items():
            for row in by_pid.get(pid, []):
                expect = re.sub(r"\s+", " ", row["text"]).strip()
                if expect == text:
                    xml_check["matches"].append(f"{row['source_id']}:{pid}")
                else:
                    xml_check["mismatches"].append({
                        "source_id": row["source_id"],
                        "paragraph_id": pid,
                        "json_text": expect,
                        "xml_text": text,
                    })
        notes.append("secondary-publisher.xml is a check file for the second paper, not a third paper.")

    for path in sorted(input_root.glob("*")):
        if path.suffix.lower() in {".md", ".txt"} and path.name not in {"task.md"} and path.is_file():
            notes.append(f"extra text file observed: {path.name}")

    return {
        "papers": list(papers.values()),
        "paragraphs": paragraphs,
        "missing": missing,
        "notes": notes,
        "xml_check": xml_check,
        "paths": {k: str(v) for k, v in paths.items()},
    }


def nid(source_id: str, kind: str, label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")[:40]
    return f"{source_id}:{kind}:{slug}"


def ledger(inv: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    entities: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    seen_e: set[str] = set()

    def add_entity(row: dict[str, Any]) -> str:
        if row["id"] not in seen_e:
            entities.append(row)
            seen_e.add(row["id"])
        return row["id"]

    paper_ids = {}
    for paper in inv["papers"]:
        sid = paper["source_id"]
        title = str(paper.get("title") or sid)
        pid = add_entity({
            "id": nid(sid, "paper", title),
            "type": "paper",
            "label": title,
            "source_id": sid,
            "paragraph_id": "metadata",
            "quote": title,
            "voice": "author_metadata",
            "locator_kind": "jats_paragraph_id",
        })
        paper_ids[sid] = pid
        if paper.get("doi"):
            add_entity({
                "id": nid(sid, "doi", str(paper["doi"])),
                "type": "identifier",
                "label": str(paper["doi"]),
                "source_id": sid,
                "paragraph_id": "metadata",
                "quote": str(paper["doi"]),
                "voice": "author_metadata",
                "locator_kind": "jats_paragraph_id",
            })
        for author in paper.get("authors") or []:
            aid = add_entity({
                "id": nid(sid, "author", author),
                "type": "researcher",
                "label": author,
                "source_id": sid,
                "paragraph_id": "metadata",
                "quote": author,
                "voice": "author_metadata",
                "locator_kind": "jats_paragraph_id",
            })
            relations.append({
                "id": f"{sid}:authored_by:{aid}",
                "type": "authored_by",
                "source": pid,
                "target": aid,
                "direction": "paper_to_researcher",
                "condition": "listed author of this paper only",
                "source_id": sid,
                "paragraph_id": "metadata",
                "quote": author,
                "evidence_strength": "metadata",
            })

    for para in inv["paragraphs"]:
        sid = para["source_id"]
        text = para["text"]
        pid = para["paragraph_id"]
        voice = "cited_other" if CITE_RE.search(text) else "author_self"
        paper_node = paper_ids.get(sid)

        for match in ABBR_RE.finditer(text):
            full = match.group("full").strip()
            abbr = match.group("abbr").strip()
            if full.lower() in {"the", "and"}:
                continue
            fid = add_entity({
                "id": nid(sid, "term", full),
                "type": "method_or_metric",
                "label": full,
                "aliases": [abbr],
                "source_id": sid,
                "paragraph_id": pid,
                "quote": quote_of(text, full),
                "voice": voice,
                "locator_kind": "jats_paragraph_id",
            })
            aid = add_entity({
                "id": nid(sid, "abbr", abbr),
                "type": "abbreviation",
                "label": abbr,
                "expands_to": full,
                "source_id": sid,
                "paragraph_id": pid,
                "quote": quote_of(text, abbr),
                "voice": voice,
                "locator_kind": "jats_paragraph_id",
            })
            relations.append({
                "id": f"{sid}:alias:{aid}:{fid}",
                "type": "abbreviation_of",
                "source": aid,
                "target": fid,
                "direction": "abbr_to_full",
                "condition": "defined in the same paragraph of this paper",
                "source_id": sid,
                "paragraph_id": pid,
                "quote": quote_of(text, match.group(0)),
                "evidence_strength": "same_paragraph_definition",
            })

        for token in ("TiO2", "XRD", "PCE", "PHE", "perovskite", "TiO₂"):
            if re.search(rf"\b{re.escape(token)}\b", text, re.I) or token in text:
                label = "TiO2" if token.lower().startswith("tio") else token
                eid = add_entity({
                    "id": nid(sid, "mention", label),
                    "type": "material_or_method",
                    "label": label,
                    "source_id": sid,
                    "paragraph_id": pid,
                    "quote": quote_of(text, label if label in text else token),
                    "voice": voice,
                    "locator_kind": "jats_paragraph_id",
                })
                if paper_node and USE_RE.search(text) and voice == "author_self":
                    relations.append({
                        "id": f"{sid}:mentions:{eid}:{pid}",
                        "type": "used_or_studied",
                        "source": paper_node,
                        "target": eid,
                        "direction": "paper_to_object",
                        "condition": "stated in this paragraph; sample identity is paper-local",
                        "source_id": sid,
                        "paragraph_id": pid,
                        "quote": quote_of(text, label if label in text else token),
                        "evidence_strength": "same_paragraph_verb",
                    })

        for match in NUM_RE.finditer(text):
            value = match.group("value")
            unit = match.group("unit").strip()
            label = f"{value} {unit}"
            mid = add_entity({
                "id": nid(sid, "measure", f"{pid}-{value}-{unit}"),
                "type": "numeric_result",
                "label": label,
                "value": value,
                "unit": unit,
                "source_id": sid,
                "paragraph_id": pid,
                "quote": quote_of(text, value),
                "voice": voice,
                "locator_kind": "jats_paragraph_id",
                "condition_text": text[:180],
            })
            if paper_node:
                relations.append({
                    "id": f"{sid}:reports:{mid}",
                    "type": "reports",
                    "source": paper_node,
                    "target": mid,
                    "direction": "paper_to_result",
                    "condition": "numeric result kept inside this paper",
                    "source_id": sid,
                    "paragraph_id": pid,
                    "quote": quote_of(text, value),
                    "evidence_strength": "same_paragraph_number",
                })

        if CITE_RE.search(text):
            for paper in inv["papers"]:
                for author in paper.get("authors") or []:
                    if author and author in text and paper["source_id"] != sid:
                        cid = add_entity({
                            "id": nid(sid, "cited", author),
                            "type": "cited_researcher",
                            "label": author,
                            "source_id": sid,
                            "paragraph_id": pid,
                            "quote": quote_of(text, author),
                            "voice": "cited_other",
                            "locator_kind": "jats_paragraph_id",
                        })
                        if paper_node:
                            relations.append({
                                "id": f"{sid}:cites:{cid}",
                                "type": "cites",
                                "source": paper_node,
                                "target": cid,
                                "direction": "paper_to_cited_person",
                                "condition": "citation, not authorship of this paper",
                                "source_id": sid,
                                "paragraph_id": pid,
                                "quote": quote_of(text, author),
                                "evidence_strength": "citation_cue",
                            })
    return entities, relations


def queries_of(case: dict[str, Any], task_text: str) -> list[str]:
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
    if len(found) < 3:
        for line in task_text.splitlines():
            m = re.match(r"^\s*\d+[\.\)]\s+(\S.*)$", line)
            if m:
                found.append(m.group(1).strip())
    defaults = [
        "What are the title, DOI, and authors of each paper, listed separately?",
        "Which surface forms appear in both papers but must not be merged?",
        "Which numeric results does each paper report, and under what conditions?",
    ]
    for q in defaults:
        if len(found) >= 3:
            break
        if q not in found:
            found.append(q)
    return found[: max(3, len(found))]


def run_queries(questions: list[str], inv: dict[str, Any], entities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    papers = inv["papers"]
    by_label: dict[str, set[str]] = {}
    for ent in entities:
        by_label.setdefault(ent["label"].lower(), set()).add(ent["source_id"])
    shared = sorted(label for label, srcs in by_label.items() if len(srcs) >= 2)
    numbers = [e for e in entities if e["type"] == "numeric_result"]
    answers = []
    for i, question in enumerate(questions, 1):
        qlow = question.lower()
        if i == 1 or "doi" in qlow or "author" in qlow or "title" in qlow or "标题" in question:
            result = [{
                "source_id": p["source_id"],
                "title": p.get("title"),
                "doi": p.get("doi"),
                "authors": p.get("authors"),
            } for p in papers]
            evidence = [{"source_id": p["source_id"], "paragraph_id": "metadata", "quote": str(p.get("title") or "")} for p in papers]
            status = "answered"
        elif i == 2 or "merge" in qlow or "合并" in question or "same" in qlow or "相同" in question:
            result = [{"label": label, "source_ids": sorted(by_label[label]), "decision": "kept_apart"} for label in shared]
            evidence = [
                {"source_id": e["source_id"], "paragraph_id": e["paragraph_id"], "quote": e["quote"]}
                for e in entities if e["label"].lower() in shared
            ]
            status = "answered"
        else:
            result = [{
                "source_id": e["source_id"],
                "label": e["label"],
                "paragraph_id": e["paragraph_id"],
                "condition_text": e.get("condition_text"),
            } for e in numbers]
            evidence = [{"source_id": e["source_id"], "paragraph_id": e["paragraph_id"], "quote": e["quote"]} for e in numbers]
            status = "answered" if numbers else "undetermined"
        answers.append({
            "query_id": f"q{i}",
            "question": question,
            "status": status,
            "result": result,
            "evidence": evidence,
            "undetermined": [] if status == "answered" else ["no numeric result extracted"],
        })
    return answers


def build_result(case: dict[str, Any], inv: dict[str, Any], entities: list[dict[str, Any]],
                 relations: list[dict[str, Any]], queries: list[dict[str, Any]]) -> dict[str, Any]:
    missing_papers = [name for name in inv["missing"] if name.endswith("material.json") and "corpus" not in name]
    status = "success"
    reason = "Both papers inventoried; every node and edge carries a paper-local locator."
    if missing_papers or len(inv["papers"]) < 2:
        status = "partial"
        reason = "One or more paper files are missing; graph is incomplete."
    if not inv["paragraphs"]:
        status = "undetermined"
        reason = "No paragraphs could be read from the provided materials."

    alignment = {
        "policy": "paper_scoped_no_cross_paper_merge",
        "merged": [],
        "kept_apart": [],
        "note": "This skill records mentions. Cross-paper identity is left unmerged.",
    }
    labels: dict[str, list[str]] = {}
    for ent in entities:
        labels.setdefault(ent["label"].lower(), []).append(ent["id"])
    for label, ids in labels.items():
        sources = {i.split(":", 1)[0] for i in ids}
        if len(sources) >= 2:
            alignment["kept_apart"].append({
                "label": label,
                "entity_ids": ids,
                "reason": "same surface form in different papers is not identity",
            })

    payload = {
        "case_id": str(case.get("case_id") or case.get("id") or "unknown"),
        "status": status,
        "status_reason": reason,
        "papers": inv["papers"],
        "entities": entities,
        "relations": relations,
        "alignment": alignment,
        "queries": queries,
        "sources": [
            {"source_id": p["source_id"], "doi": p.get("doi"), "files": inv["paths"]}
            for p in inv["papers"]
        ],
        "uncertainty": inv["notes"] + [
            "Locations are organizer JATS paragraph IDs, not PDF page numbers.",
            "Mechanical extraction is incomplete relative to a full named-entity model.",
        ],
        "change_records": [
            {"action": "ledger_built", "detail": f"{len(entities)} entities, {len(relations)} relations"}
        ],
        "limits": [
            "No cross-paper merge is performed.",
            "No PDF page numbers are invented.",
            "Numeric results are not combined across papers.",
        ],
        "artifacts": ["result.json", "source_ledger.json", "graph.json"],
        "output_contract": case.get("output_contract") or {},
        "xml_check": inv["xml_check"],
        "reading_result": {
            "entities": len(entities),
            "relations": len(relations),
            "queries": len(queries),
        },
    }
    for name in contract_names(case):
        payload.setdefault(name, None)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case")
    parser.add_argument("--input-root")
    parser.add_argument("--work")
    parser.add_argument("--output")
    args = parser.parse_args()

    input_root = Path(args.input_root or ("/input" if Path("/input").exists() else "."))
    case_path = Path(args.case or (input_root / "case.json"))
    work = Path(args.work or ("/app/work" if Path("/app").exists() else "./work"))
    output = Path(args.output or ("/app/output" if Path("/app").exists() else "./output"))
    if output.suffix == ".json":
        out_dir = output.parent
        result_path = output
    else:
        out_dir = output
        result_path = output / "result.json"
    work.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    case: dict[str, Any] = {}
    if case_path.is_file():
        loaded = load_json(case_path)
        if isinstance(loaded, dict):
            case = loaded
    task_path = input_root / "task.md"
    task_text = task_path.read_text(encoding="utf-8") if task_path.is_file() else ""

    inv = inventory(case, input_root)
    write_json(work / "inventory.json", inv)
    entities, relations = ledger(inv)
    questions = queries_of(case, task_text)
    queries = run_queries(questions, inv, entities)
    result = build_result(case, inv, entities, relations, queries)
    write_json(result_path, result)
    write_json(out_dir / "source_ledger.json", {
        "papers": inv["papers"],
        "entities": entities,
        "relations": relations,
        "xml_check": inv["xml_check"],
    })
    write_json(out_dir / "graph.json", {"entities": entities, "relations": relations})
    print(f"wrote {result_path} status={result['status']} entities={len(entities)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
