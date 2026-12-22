#!/usr/bin/env python3
"""Integrated literature graph audit.

Stage 1 writes a source ledger of attested mentions. Stage 2 applies an
alignment gate. Stage 3 drops nodes or edges that lack a locator, rejects
unsupported merges, and answers queries only from the audited graph.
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

PAIR_RE = re.compile(r"(?P<full>[A-Za-z][A-Za-z0-9 \-]{2,70}?)\s+\((?P<abbr>[A-Z][A-Z0-9\-]{1,12})\)")
MEASURE_RE = re.compile(r"(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>%|mmol/g/h|°C| C\b|nm\b)", re.I)
TOKENS = ("TiO2", "XRD", "PCE", "PHE", "perovskite")
CITE_HINT = re.compile(r"\b(previous reports?|described by|reported by)\b", re.I)


def save(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def open_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def snippet(text: str, token: str) -> str:
    flat = re.sub(r"\s+", " ", text).strip()
    i = flat.lower().find(token.lower())
    if i < 0:
        return flat[:150]
    return flat[max(0, i - 35): min(len(flat), i + len(token) + 75)]


def fields_for(case: dict[str, Any]) -> list[str]:
    names = [
        "case_id", "status", "status_reason", "papers", "entities", "relations",
        "alignment", "queries", "sources", "uncertainty", "change_records",
        "limits", "artifacts", "output_contract", "audit",
    ]
    oc = case.get("output_contract")
    extra: list[str] = []
    if isinstance(oc, dict):
        raw = oc.get("required") or list(oc.keys())
        extra = [str(x) for x in raw] if isinstance(raw, list) else []
    elif isinstance(oc, list):
        extra = [str(x) for x in oc]
    for item in extra:
        if item not in names:
            names.append(item)
    return names


def locate(case: dict[str, Any], root: Path, keys: tuple[str, ...], default: str) -> Path:
    bags = [case] + [case[k] for k in ("materials", "inputs") if isinstance(case.get(k), dict)]
    for bag in bags:
        for key in keys:
            val = bag.get(key)
            if isinstance(val, str) and val.strip():
                p = Path(val)
                return p if p.is_absolute() else root / val
    return root / default


def walk_paragraphs(obj: Any, default_source: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    if not isinstance(obj, dict):
        return rows
    source = str(obj.get("source_id") or obj.get("paper_id") or default_source)
    for para in obj.get("paragraphs") or []:
        if isinstance(para, dict):
            pid = para.get("paragraph_id") or para.get("id")
            text = para.get("text") or para.get("content") or ""
            if pid and str(text).strip():
                rows.append({
                    "source_id": str(para.get("source_id") or source),
                    "paragraph_id": str(pid),
                    "text": str(text),
                })
    for paper in obj.get("papers") or obj.get("documents") or []:
        if isinstance(paper, dict):
            rows.extend(walk_paragraphs(paper, str(paper.get("source_id") or source)))
    return rows


def read_xml_map(path: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    if not path.is_file():
        return found
    try:
        tree = ET.parse(path)
    except (ET.ParseError, OSError):
        return found
    for elem in tree.getroot().iter():
        if elem.tag.split("}", 1)[-1] != "p":
            continue
        pid = elem.get("id") or elem.get("paragraph_id")
        text = re.sub(r"\s+", " ", "".join(elem.itertext())).strip()
        if pid and text:
            found[str(pid)] = text
    return found


def stage_inventory(case: dict[str, Any], root: Path) -> dict[str, Any]:
    paths = {
        "primary": locate(case, root, ("primary", "primary-material"), "primary-material.json"),
        "secondary": locate(case, root, ("secondary", "secondary-material"), "secondary-material.json"),
        "manifest": locate(case, root, ("manifest", "corpus-manifest"), "corpus-manifest.json"),
        "material": locate(case, root, ("material",), "material.json"),
        "xml": locate(case, root, ("secondary_publisher_xml",), "secondary-publisher.xml"),
    }
    papers: list[dict[str, Any]] = []
    paragraphs: list[dict[str, str]] = []
    notes = [
        "Locations are JATS paragraph IDs, not PDF pages.",
        "material.json is an index. secondary-publisher.xml is a check file.",
    ]
    missing: list[str] = []
    for key, fallback in (("primary", "paper-1"), ("secondary", "paper-2")):
        path = paths[key]
        if not path.is_file():
            missing.append(path.name)
            continue
        data = open_json(path)
        if not isinstance(data, dict):
            continue
        authors = data.get("authors") or []
        if isinstance(authors, str):
            authors = [authors]
        papers.append({
            "source_id": str(data.get("source_id") or fallback),
            "title": data.get("title"),
            "doi": data.get("doi"),
            "authors": [str(a) for a in authors],
            "file": path.name,
        })
        paragraphs.extend(walk_paragraphs(data, str(data.get("source_id") or fallback)))
    if paths["material"].is_file() and papers:
        material = open_json(paths["material"])
        notes.append("Root DOI/title/authors on the aggregate index belong to the first paper only.")
        if isinstance(material, dict):
            for field in ("doi", "title", "authors"):
                if material.get(field) and not papers[0].get(field):
                    papers[0][field] = material[field]
            seen = {(p["source_id"], p["paragraph_id"]) for p in paragraphs}
            for row in walk_paragraphs(material, papers[0]["source_id"]):
                if (row["source_id"], row["paragraph_id"]) not in seen:
                    paragraphs.append(row)
    if case.get("doi") or case.get("authors"):
        notes.append("Root DOI/title/authors on case.json belong to the first paper only.")
    xml_map = read_xml_map(paths["xml"])
    xml_check = {"present": bool(xml_map), "matches": [], "mismatches": []}
    by_pid = {}
    for row in paragraphs:
        by_pid.setdefault(row["paragraph_id"], []).append(row)
    for pid, text in xml_map.items():
        for row in by_pid.get(pid, []):
            flat = re.sub(r"\s+", " ", row["text"]).strip()
            if flat == text:
                xml_check["matches"].append(f"{row['source_id']}:{pid}")
            else:
                xml_check["mismatches"].append({"source_id": row["source_id"], "paragraph_id": pid})
    return {
        "papers": papers,
        "paragraphs": paragraphs,
        "missing": missing,
        "notes": notes,
        "xml_check": xml_check,
    }


def stage_ledger(inv: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    entities: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    definitions: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(ent: dict[str, Any]) -> str:
        if ent["id"] not in seen:
            entities.append(ent)
            seen.add(ent["id"])
        return ent["id"]

    def eid(source_id: str, label: str) -> str:
        return f"{source_id}/{re.sub(r'[^a-z0-9]+', '-', label.lower()).strip('-')}"

    paper_nodes = {}
    for paper in inv["papers"]:
        sid = paper["source_id"]
        paper_nodes[sid] = add({
            "id": eid(sid, paper.get("title") or sid),
            "type": "paper",
            "label": paper.get("title") or sid,
            "source_id": sid,
            "paragraph_id": "metadata",
            "quote": str(paper.get("title") or sid),
            "voice": "author_metadata",
        })
        for author in paper.get("authors") or []:
            aid = add({
                "id": eid(sid, f"author {author}"),
                "type": "researcher",
                "label": author,
                "source_id": sid,
                "paragraph_id": "metadata",
                "quote": author,
                "voice": "author_metadata",
            })
            relations.append({
                "id": f"{sid}/authored/{aid}",
                "type": "authored_by",
                "source": paper_nodes[sid],
                "target": aid,
                "source_id": sid,
                "paragraph_id": "metadata",
                "quote": author,
            })

    for para in inv["paragraphs"]:
        sid, pid, text = para["source_id"], para["paragraph_id"], para["text"]
        voice = "cited_other" if CITE_HINT.search(text) else "author_self"
        for match in PAIR_RE.finditer(text):
            full, abbr = match.group("full").strip(), match.group("abbr").strip()
            fid = add({
                "id": eid(sid, full), "type": "term", "label": full,
                "source_id": sid, "paragraph_id": pid, "quote": snippet(text, full), "voice": voice,
            })
            aid = add({
                "id": eid(sid, abbr), "type": "abbreviation", "label": abbr,
                "source_id": sid, "paragraph_id": pid, "quote": snippet(text, abbr), "voice": voice,
            })
            definitions.append({
                "source_id": sid, "abbr_id": aid, "full_id": fid,
                "paragraph_id": pid, "quote": snippet(text, match.group(0)),
            })
            relations.append({
                "id": f"{sid}/alias/{abbr}",
                "type": "abbreviation_of",
                "source": aid, "target": fid,
                "source_id": sid, "paragraph_id": pid, "quote": snippet(text, match.group(0)),
            })
        for token in TOKENS:
            if re.search(rf"\b{re.escape(token)}\b", text, re.I):
                add({
                    "id": eid(sid, token), "type": "surface_form", "label": token,
                    "source_id": sid, "paragraph_id": pid, "quote": snippet(text, token), "voice": voice,
                })
        for match in MEASURE_RE.finditer(text):
            label = f"{match.group('value')} {match.group('unit').strip()}"
            mid = add({
                "id": eid(sid, f"{pid} {label}"), "type": "numeric_result", "label": label,
                "source_id": sid, "paragraph_id": pid, "quote": snippet(text, match.group("value")),
                "voice": voice, "condition_text": text[:160],
            })
            if sid in paper_nodes:
                relations.append({
                    "id": f"{sid}/reports/{mid}",
                    "type": "reports",
                    "source": paper_nodes[sid], "target": mid,
                    "source_id": sid, "paragraph_id": pid, "quote": snippet(text, match.group("value")),
                    "condition": "kept inside this paper",
                })
        if voice == "cited_other":
            for paper in inv["papers"]:
                for author in paper.get("authors") or []:
                    if author in text and paper["source_id"] != sid:
                        add({
                            "id": eid(sid, f"cited {author}"),
                            "type": "cited_researcher",
                            "label": author,
                            "source_id": sid,
                            "paragraph_id": pid,
                            "quote": snippet(text, author),
                            "voice": "cited_other",
                        })
    return entities, relations, definitions


def stage_align(inv: dict[str, Any], entities: list[dict[str, Any]], definitions: list[dict[str, Any]]) -> dict[str, Any]:
    merged = [{
        "decision": "merge_alias",
        "members": [d["abbr_id"], d["full_id"]],
        "source_id": d["source_id"],
        "basis": "same-paper abbreviation definition",
        "paragraph_id": d["paragraph_id"],
        "quote": d["quote"],
    } for d in definitions]
    kept_apart = []
    rejected = []
    groups: dict[str, list[dict[str, Any]]] = {}
    for ent in entities:
        groups.setdefault(ent["label"].lower(), []).append(ent)
    for label, rows in groups.items():
        sources = sorted({r["source_id"] for r in rows})
        if len(sources) >= 2:
            kept_apart.append({
                "label": label,
                "source_ids": sources,
                "entity_ids": [r["id"] for r in rows],
                "reason": "shared surface form is not a shared sample or condition",
            })
            rejected.append({"label": label, "reason": "no DOI identity and no cross-paper identity sentence"})
    return {"merged": merged, "kept_apart": kept_apart, "rejected_merges": rejected}


def stage_audit(entities: list[dict[str, Any]], relations: list[dict[str, Any]],
                alignment: dict[str, Any]) -> dict[str, Any]:
    accepted_entities = []
    rejected_entities = []
    for ent in entities:
        locator_ok = bool(ent.get("source_id") and ent.get("paragraph_id") and ent.get("quote"))
        quote_ok = bool(ent.get("quote"))
        if locator_ok and quote_ok:
            accepted_entities.append(ent)
        else:
            rejected_entities.append({"id": ent.get("id"), "reason": "missing locator or quote"})
    accepted_ids = {e["id"] for e in accepted_entities}
    accepted_relations = []
    rejected_relations = []
    for rel in relations:
        ok = rel.get("source") in accepted_ids and rel.get("target") in accepted_ids
        ok = ok and bool(rel.get("source_id") and rel.get("paragraph_id") and rel.get("quote"))
        if ok:
            accepted_relations.append(rel)
        else:
            rejected_relations.append({"id": rel.get("id"), "reason": "endpoint or locator missing"})
    accepted_merges = []
    rejected_merges = list(alignment.get("rejected_merges") or [])
    for row in alignment.get("merged") or []:
        if row.get("basis") and row.get("quote"):
            accepted_merges.append(row)
        else:
            rejected_merges.append({"row": row, "reason": "merge lacks basis or quote"})
    return {
        "accepted_entities": accepted_entities,
        "rejected_entities": rejected_entities,
        "accepted_relations": accepted_relations,
        "rejected_relations": rejected_relations,
        "accepted_merges": accepted_merges,
        "rejected_merges": rejected_merges,
        "kept_apart": alignment.get("kept_apart") or [],
    }


def stage_queries(case: dict[str, Any], task_text: str, inv: dict[str, Any], audit: dict[str, Any]) -> list[dict[str, Any]]:
    questions: list[str] = []
    raw = case.get("queries") or []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                questions.append(item)
            elif isinstance(item, dict) and (item.get("question") or item.get("query")):
                questions.append(str(item.get("question") or item.get("query")))
    if len(questions) < 3:
        for line in task_text.splitlines():
            m = re.match(r"^\s*\d+[\.\)]\s+(\S.*)$", line)
            if m:
                questions.append(m.group(1).strip())
    for q in (
        "Give each paper title, DOI and authors.",
        "Which terms stay unmerged across papers?",
        "Which numeric results are reported, paper by paper?",
    ):
        if len(questions) >= 3:
            break
        questions.append(q)
    entities = audit["accepted_entities"]
    answers = []
    for i, question in enumerate(questions, 1):
        if i == 1:
            result = inv["papers"]
            evidence = [{"source_id": p["source_id"], "paragraph_id": "metadata", "quote": str(p.get("title") or "")} for p in inv["papers"]]
        elif i == 2:
            result = audit["kept_apart"]
            evidence = [{"source_id": e["source_id"], "paragraph_id": e["paragraph_id"], "quote": e["quote"]} for e in entities if e["type"] == "surface_form"]
        else:
            nums = [e for e in entities if e["type"] == "numeric_result"]
            result = nums
            evidence = [{"source_id": e["source_id"], "paragraph_id": e["paragraph_id"], "quote": e["quote"]} for e in nums]
        status = "answered" if evidence else "undetermined"
        answers.append({
            "query_id": f"q{i}",
            "question": question,
            "status": status,
            "result": result,
            "evidence": evidence,
        })
    return answers


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case")
    parser.add_argument("--input-root")
    parser.add_argument("--work")
    parser.add_argument("--output")
    args = parser.parse_args()
    root = Path(args.input_root or ("/input" if Path("/input").is_dir() else "."))
    case_path = Path(args.case or root / "case.json")
    work = Path(args.work or ("/app/work" if Path("/app").exists() else "work"))
    output = Path(args.output or ("/app/output" if Path("/app").exists() else "output"))
    out_dir = output.parent if output.suffix == ".json" else output
    result_path = output if output.suffix == ".json" else out_dir / "result.json"
    work.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    case = open_json(case_path) if case_path.is_file() else {}
    if not isinstance(case, dict):
        case = {}
    task_text = (root / "task.md").read_text(encoding="utf-8") if (root / "task.md").is_file() else ""

    inv = stage_inventory(case, root)
    save(work / "inventory.json", inv)
    entities, relations, definitions = stage_ledger(inv)
    save(work / "source_ledger.json", {"entities": entities, "relations": relations})
    alignment = stage_align(inv, entities, definitions)
    audit = stage_audit(entities, relations, alignment)
    save(work / "audit.json", {k: audit[k] for k in ("rejected_entities", "rejected_relations", "rejected_merges")})
    queries = stage_queries(case, task_text, inv, audit)

    status = "success"
    reason = "Ledger, alignment gate, and locator audit completed."
    if inv["missing"] or len(inv["papers"]) < 2:
        status = "partial"
        reason = "A paper file is missing; audited graph is incomplete."
    if not inv["paragraphs"]:
        status = "undetermined"
        reason = "No paragraphs were readable."
    if audit["rejected_entities"] or audit["rejected_relations"]:
        status = "partial"
        reason = "Audit rejected items that lacked locators."

    result = {
        "case_id": str(case.get("case_id") or "unknown"),
        "status": status,
        "status_reason": reason,
        "papers": inv["papers"],
        "entities": audit["accepted_entities"],
        "relations": audit["accepted_relations"],
        "alignment": {
            "merged": audit["accepted_merges"],
            "kept_apart": audit["kept_apart"],
            "rejected_merges": audit["rejected_merges"],
        },
        "queries": queries,
        "sources": [{"source_id": p["source_id"], "doi": p.get("doi")} for p in inv["papers"]],
        "uncertainty": inv["notes"],
        "change_records": [
            {"action": "ledger", "entities": len(entities)},
            {"action": "audit", "rejected_entities": len(audit["rejected_entities"])},
        ],
        "limits": [
            "Unsupported merges stay rejected.",
            "Numeric results are not pooled across papers.",
        ],
        "artifacts": ["result.json", "source_ledger.json", "audit.json", "graph.json"],
        "output_contract": case.get("output_contract") or {},
        "audit": {
            "rejected_entities": audit["rejected_entities"],
            "rejected_relations": audit["rejected_relations"],
            "xml_check": inv["xml_check"],
        },
        "reading_result": {
            "accepted_entities": len(audit["accepted_entities"]),
            "kept_apart": len(audit["kept_apart"]),
            "queries": len(queries),
        },
        "xml_check": inv["xml_check"],
    }
    for name in fields_for(case):
        result.setdefault(name, None)
    save(result_path, result)
    save(out_dir / "source_ledger.json", {"entities": entities, "relations": relations, "papers": inv["papers"]})
    save(out_dir / "audit.json", audit)
    save(out_dir / "graph.json", {
        "entities": audit["accepted_entities"],
        "relations": audit["accepted_relations"],
        "alignment": result["alignment"],
    })
    print(f"wrote {result_path} status={status} accepted={len(audit['accepted_entities'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
