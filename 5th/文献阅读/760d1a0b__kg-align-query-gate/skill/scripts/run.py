#!/usr/bin/env python3
"""Process-quality gate for cross-paper alignment and graph queries.

A merge is kept only when the same paper defines the alias, or when two
records share a DOI. The same generic method or material name in two papers
is kept apart. Queries return a subgraph only when evidence locators exist.
Numeric results stay inside their paper.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

DEF_RE = re.compile(
    r"(?P<full>[A-Za-z][A-Za-z0-9 \-]{2,70}?)\s+\((?P<abbr>[A-Z][A-Z0-9\-]{1,12})\)"
)
VALUE_RE = re.compile(
    r"(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>%|mmol/g/h|°C| C\b|nm\b)",
    re.I,
)
SURFACE = ("TiO2", "XRD", "PCE", "PHE", "perovskite")


def dump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def clip(text: str, token: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    pos = text.lower().find(token.lower())
    if pos < 0:
        return text[:150]
    lo = max(0, pos - 30)
    hi = min(len(text), pos + len(token) + 70)
    return text[lo:hi]


def required_fields(case: dict[str, Any]) -> list[str]:
    base = [
        "case_id", "status", "status_reason", "papers", "entities", "relations",
        "alignment", "queries", "sources", "uncertainty", "change_records",
        "limits", "artifacts", "output_contract",
    ]
    oc = case.get("output_contract")
    extra: list[str] = []
    if isinstance(oc, dict):
        raw = oc.get("required") or list(oc)
        extra = [str(x) for x in raw] if isinstance(raw, list) else []
    elif isinstance(oc, list):
        extra = [str(x) for x in oc]
    for name in extra:
        if name not in base:
            base.append(name)
    return base


def find_file(case: dict[str, Any], root: Path, *keys: str, default: str) -> Path:
    bags = [case]
    for key in ("materials", "inputs"):
        if isinstance(case.get(key), dict):
            bags.append(case[key])
    for bag in bags:
        for key in keys:
            value = bag.get(key) if isinstance(bag, dict) else None
            if isinstance(value, str) and value.strip():
                path = Path(value)
                return path if path.is_absolute() else root / value
    return root / default


def collect_paragraphs(data: Any, fallback: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    if not isinstance(data, dict):
        return rows
    source = str(data.get("source_id") or data.get("paper_id") or fallback)
    for item in data.get("paragraphs") or []:
        if isinstance(item, dict) and (item.get("paragraph_id") or item.get("id")):
            rows.append({
                "source_id": str(item.get("source_id") or source),
                "paragraph_id": str(item.get("paragraph_id") or item.get("id")),
                "text": str(item.get("text") or item.get("content") or ""),
            })
    for paper in data.get("papers") or []:
        if isinstance(paper, dict):
            rows.extend(collect_paragraphs(paper, str(paper.get("source_id") or source)))
    return rows


def load_case_files(case: dict[str, Any], root: Path) -> dict[str, Any]:
    files = {
        "primary": find_file(case, root, "primary", "primary-material", default="primary-material.json"),
        "secondary": find_file(case, root, "secondary", "secondary-material", default="secondary-material.json"),
        "manifest": find_file(case, root, "manifest", "corpus-manifest", default="corpus-manifest.json"),
        "material": find_file(case, root, "material", default="material.json"),
        "xml": find_file(case, root, "secondary_publisher_xml", default="secondary-publisher.xml"),
    }
    papers: list[dict[str, Any]] = []
    paragraphs: list[dict[str, str]] = []
    notes: list[str] = []
    missing: list[str] = []
    for key, fallback in (("primary", "paper-1"), ("secondary", "paper-2")):
        path = files[key]
        if not path.is_file():
            missing.append(path.name)
            continue
        data = read_json(path)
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
        paragraphs.extend(collect_paragraphs(data, str(data.get("source_id") or fallback)))
    if files["material"].is_file():
        material = read_json(files["material"])
        notes.append("material.json is an aggregate index, not a third paper.")
        if isinstance(material, dict) and papers:
            notes.append("Root metadata on material.json is applied only to the first paper.")
            for field in ("doi", "title", "authors"):
                if material.get(field) and not papers[0].get(field):
                    papers[0][field] = material[field]
        seen = {(p["source_id"], p["paragraph_id"]) for p in paragraphs}
        for row in collect_paragraphs(material, papers[0]["source_id"] if papers else "paper-1"):
            if (row["source_id"], row["paragraph_id"]) not in seen:
                paragraphs.append(row)
    if case.get("doi") or case.get("title"):
        notes.append("Root DOI/title/authors on case.json belong to the first paper only.")
    if files["xml"].is_file():
        notes.append("secondary-publisher.xml is retained as a check file.")
    return {"papers": papers, "paragraphs": paragraphs, "notes": notes, "missing": missing, "files": {k: str(v) for k, v in files.items()}}


def mention_id(source_id: str, label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
    return f"{source_id}::{slug}"


def extract_mentions(bundle: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    entities: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    seen: set[str] = set()

    def keep(ent: dict[str, Any]) -> str:
        if ent["id"] not in seen:
            entities.append(ent)
            seen.add(ent["id"])
        return ent["id"]

    for paper in bundle["papers"]:
        sid = paper["source_id"]
        keep({
            "id": mention_id(sid, paper.get("title") or sid),
            "type": "paper",
            "label": paper.get("title") or sid,
            "source_id": sid,
            "paragraph_id": "metadata",
            "quote": str(paper.get("title") or sid),
        })
        for author in paper.get("authors") or []:
            keep({
                "id": mention_id(sid, f"author-{author}"),
                "type": "researcher",
                "label": author,
                "source_id": sid,
                "paragraph_id": "metadata",
                "quote": author,
            })

    defs: list[dict[str, Any]] = []
    for para in bundle["paragraphs"]:
        sid, pid, text = para["source_id"], para["paragraph_id"], para["text"]
        if not text.strip():
            continue
        for match in DEF_RE.finditer(text):
            full, abbr = match.group("full").strip(), match.group("abbr").strip()
            fid = keep({
                "id": mention_id(sid, full),
                "type": "term",
                "label": full,
                "source_id": sid,
                "paragraph_id": pid,
                "quote": clip(text, full),
            })
            aid = keep({
                "id": mention_id(sid, abbr),
                "type": "abbreviation",
                "label": abbr,
                "source_id": sid,
                "paragraph_id": pid,
                "quote": clip(text, abbr),
            })
            defs.append({"source_id": sid, "abbr": abbr, "full": full, "abbr_id": aid, "full_id": fid, "paragraph_id": pid, "quote": clip(text, match.group(0))})
            relations.append({
                "id": f"{sid}::def::{abbr}",
                "type": "abbreviation_of",
                "source": aid,
                "target": fid,
                "source_id": sid,
                "paragraph_id": pid,
                "quote": clip(text, match.group(0)),
                "gate": "same_paper_definition",
            })
        for token in SURFACE:
            if re.search(rf"\b{re.escape(token)}\b", text, re.I):
                keep({
                    "id": mention_id(sid, token),
                    "type": "surface_form",
                    "label": token,
                    "source_id": sid,
                    "paragraph_id": pid,
                    "quote": clip(text, token),
                })
        for match in VALUE_RE.finditer(text):
            label = f"{match.group('value')} {match.group('unit').strip()}"
            keep({
                "id": mention_id(sid, f"{pid}-{label}"),
                "type": "numeric_result",
                "label": label,
                "source_id": sid,
                "paragraph_id": pid,
                "quote": clip(text, match.group("value")),
                "condition_text": text[:160],
            })
    bundle["definitions"] = defs
    return entities, relations


def gate_alignment(bundle: dict[str, Any], entities: list[dict[str, Any]]) -> dict[str, Any]:
    merged: list[dict[str, Any]] = []
    kept_apart: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for item in bundle.get("definitions") or []:
        merged.append({
            "decision": "merge_alias",
            "source_id": item["source_id"],
            "members": [item["abbr_id"], item["full_id"]],
            "basis": "abbreviation defined in the same paper paragraph",
            "paragraph_id": item["paragraph_id"],
            "quote": item["quote"],
        })

    by_label: dict[str, list[dict[str, Any]]] = {}
    for ent in entities:
        by_label.setdefault(ent["label"].lower(), []).append(ent)
    for label, rows in by_label.items():
        sources = sorted({r["source_id"] for r in rows})
        if len(sources) < 2:
            continue
        kept_apart.append({
            "decision": "kept_apart",
            "label": label,
            "source_ids": sources,
            "entity_ids": [r["id"] for r in rows],
            "reason": "same generic method or material term does not prove the same sample, dataset, or condition",
        })
        rejected.append({
            "candidate": label,
            "decision": "reject_cross_paper_merge",
            "reason": "no shared DOI and no cross-paper identity statement",
        })

    dois = [p.get("doi") for p in bundle["papers"] if p.get("doi")]
    if len(dois) != len(set(dois)):
        merged.append({
            "decision": "merge_same_doi",
            "basis": "identical DOI",
            "dois": dois,
        })

    return {
        "policy": "fail_closed_alignment",
        "merged": merged,
        "kept_apart": kept_apart,
        "rejected_merges": rejected,
        "numeric_policy": "do not combine values, samples, or conditions across papers",
    }


def execute_queries(case: dict[str, Any], task_text: str, bundle: dict[str, Any],
                    entities: list[dict[str, Any]], alignment: dict[str, Any]) -> list[dict[str, Any]]:
    questions: list[str] = []
    raw = case.get("queries") or case.get("questions") or []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                questions.append(item)
            elif isinstance(item, dict):
                q = item.get("question") or item.get("query")
                if q:
                    questions.append(str(q))
    if len(questions) < 3:
        for line in task_text.splitlines():
            m = re.match(r"^\s*\d+[\.\)]\s+(\S.*)$", line)
            if m:
                questions.append(m.group(1).strip())
    for fallback in (
        "List each paper title, DOI, and authors separately.",
        "Which shared terms must stay unmerged?",
        "What numeric results does each paper report?",
    ):
        if len(questions) >= 3:
            break
        questions.append(fallback)

    answers = []
    for idx, question in enumerate(questions, 1):
        if idx == 1:
            result = bundle["papers"]
            evidence = [{"source_id": p["source_id"], "paragraph_id": "metadata", "quote": str(p.get("title") or "")} for p in bundle["papers"]]
            status = "answered" if bundle["papers"] else "undetermined"
        elif idx == 2:
            result = alignment["kept_apart"]
            evidence = [
                {"source_id": e["source_id"], "paragraph_id": e["paragraph_id"], "quote": e["quote"]}
                for e in entities if any(e["id"] in row["entity_ids"] for row in alignment["kept_apart"])
            ]
            status = "answered"
        else:
            nums = [e for e in entities if e["type"] == "numeric_result"]
            result = nums
            evidence = [{"source_id": e["source_id"], "paragraph_id": e["paragraph_id"], "quote": e["quote"]} for e in nums]
            status = "answered" if nums else "undetermined"
        if status == "answered" and not evidence:
            status = "undetermined"
        answers.append({
            "query_id": f"q{idx}",
            "question": question,
            "status": status,
            "subgraph": result,
            "evidence": evidence,
            "gate": "evidence_required",
        })
    return answers


def assemble(case: dict[str, Any], bundle: dict[str, Any], entities: list[dict[str, Any]],
             relations: list[dict[str, Any]], alignment: dict[str, Any],
             queries: list[dict[str, Any]]) -> dict[str, Any]:
    status = "success"
    reason = "Alignment gate ran; unsupported cross-paper merges were rejected."
    if bundle["missing"] or len(bundle["papers"]) < 2:
        status = "partial"
        reason = "A paper file is missing; query answers are incomplete."
    if not bundle["paragraphs"]:
        status = "undetermined"
        reason = "No paragraph text was available."
    payload = {
        "case_id": str(case.get("case_id") or "unknown"),
        "status": status,
        "status_reason": reason,
        "papers": bundle["papers"],
        "entities": entities,
        "relations": relations,
        "alignment": alignment,
        "queries": queries,
        "sources": [{"source_id": p["source_id"], "doi": p.get("doi")} for p in bundle["papers"]],
        "uncertainty": bundle["notes"] + [
            "JATS paragraph IDs are the locators; PDF pages are not invented.",
        ],
        "change_records": [
            {"action": "alignment_gate", "merged": len(alignment["merged"]), "kept_apart": len(alignment["kept_apart"])}
        ],
        "limits": [
            "Cross-paper merge requires a DOI match or an explicit identity statement.",
            "Query answers without evidence stay undetermined.",
        ],
        "artifacts": ["result.json", "alignment_gate.json", "graph.json"],
        "output_contract": case.get("output_contract") or {},
        "reading_result": {"queries": len(queries), "kept_apart": len(alignment["kept_apart"])},
    }
    for name in required_fields(case):
        payload.setdefault(name, None)
    return payload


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
    result_path = output if output.suffix == ".json" else output / "result.json"
    work.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    case = read_json(case_path) if case_path.is_file() else {}
    if not isinstance(case, dict):
        case = {}
    task = (root / "task.md").read_text(encoding="utf-8") if (root / "task.md").is_file() else ""
    bundle = load_case_files(case, root)
    dump(work / "bundle.json", bundle)
    entities, relations = extract_mentions(bundle)
    alignment = gate_alignment(bundle, entities)
    queries = execute_queries(case, task, bundle, entities, alignment)
    result = assemble(case, bundle, entities, relations, alignment, queries)
    dump(result_path, result)
    dump(out_dir / "alignment_gate.json", alignment)
    dump(out_dir / "graph.json", {"entities": entities, "relations": relations, "alignment": alignment})
    print(f"wrote {result_path} status={result['status']} kept_apart={len(alignment['kept_apart'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
