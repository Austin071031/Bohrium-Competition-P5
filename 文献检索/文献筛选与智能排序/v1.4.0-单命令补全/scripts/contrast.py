#!/usr/bin/env python3
"""Local self-contrast: same input batch scored with three strategies.

B0 (parent-style): title term overlap x2 + abstract overlap x1, thresholds
0.6/0.3, exact-key dedup only.
B1 (this version): the deterministic three-value criteria-grid pipeline
(v1.1.0 keyword match -- the fallback path).
B2 (this version, judgment in the loop): the same pipeline fed by the evaluator
Agent's quote-gated judgments; equals B1 on records with no judgment.

Only reproducible counts are emitted; no accuracy claims are made because no
annotation standard / whiteboard is required by this module.  The output is a
local self-contrast, explicitly not a platform whiteboard.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from normalize import TITLE_KEYS, ABSTRACT_KEYS, token_set, text_of, title_key, norm_doi


def _b0_decision(overlap: float) -> str:
    if overlap >= 0.6:
        return "keep"
    if overlap >= 0.3:
        return "pending"
    return "exclude"


def _b2_block(keyword_decisions: dict[str, str] | None, model_decisions: dict[str, str] | None) -> dict[str, Any]:
    """B2 minus B1 decision counts on exactly the records the Agent judged."""
    kd = keyword_decisions or {}
    md = model_decisions or {}
    judged = sorted(md)
    pairs: list[dict[str, Any]] = []
    same = 0
    for doc_id in judged:
        kw = kd.get(doc_id)
        model = md.get(doc_id)
        if kw == model:
            same += 1
        else:
            pairs.append({"doc_id": doc_id, "keyword": kw, "model": model})
    return {
        "records_with_judgment": len(judged),
        "flips_vs_keyword": {"same": same, "changed": len(pairs), "pairs": pairs},
        "decisions_model": {d: md[d] for d in judged},
        "decisions_keyword": {d: kd.get(d) for d in judged},
        "note": "B2 = quote-gated Agent judgment, B1 = deterministic keyword grid on the same records; counts only, no accuracy claim.",
    }


def run_contrast(
    case: dict[str, Any],
    info: dict[str, Any],
    records: list[dict[str, Any]],
    bundles: list[dict[str, Any]],
    queue: list[dict[str, Any]],
    k: int,
    keyword_decisions: dict[str, str] | None = None,
    model_decisions: dict[str, str] | None = None,
) -> dict[str, Any]:
    if not records:
        return {"kind": "not_run"}
    q = set(info["question_tokens"])
    if not q:
        return {"kind": "not_run"}

    b0_rows: list[dict[str, Any]] = []
    for rec in records:
        title = text_of(rec, *TITLE_KEYS)
        abstract = text_of(rec, *ABSTRACT_KEYS)
        tt = token_set(title)
        at = token_set(abstract)
        denom = len(q)
        title_ov = len(tt & q) / denom
        abs_ov = len(at & q) / denom
        score = 2 * title_ov + abs_ov
        b0_rows.append({"doc_id": rec["_doc_id"], "score": score, "decision": _b0_decision(score)})
    b0_order = {"keep": 0, "pending": 1, "exclude": 2}
    b0_rows.sort(key=lambda r: (b0_order[r["decision"]], -r["score"], r["doc_id"]))
    b0_top10 = [r["doc_id"] for r in b0_rows[:10]]

    b1_by_id = {b["doc_id"]: b for b in bundles}
    core_ids = [c["doc_id"] for c in sorted([c for c in bundles if c["rank"] is not None], key=lambda x: (x["rank"]))][:k]
    title_trap_ids = [b["doc_id"] for b in bundles if "title_trap" in b["candidate"]["flags"]]
    b0_top10_traps = len([d for d in title_trap_ids if d in b0_top10])
    b1_top10_traps = len([d for d in title_trap_ids if d in core_ids])

    # decision flips
    flips: dict[str, int] = {"b0_keep_b1_pending": 0, "b0_keep_b1_exclude": 0, "b0_exclude_b1_keep": 0}
    identical = 0
    for r in b0_rows:
        b1 = b1_by_id[r["doc_id"]]
        d1 = b1["decision"]
        if r["decision"] == d1:
            identical += 1
        elif r["decision"] == "keep" and d1 == "pending":
            flips["b0_keep_b1_pending"] += 1
        elif r["decision"] == "keep" and d1 == "exclude":
            flips["b0_keep_b1_exclude"] += 1
        elif r["decision"] == "exclude" and d1 == "keep":
            flips["b0_exclude_b1_keep"] += 1

    # duplicates
    b0_merged = _b0_exact_duplicates(records)
    from dedup import cluster_records

    clusters, _ = cluster_records(records)
    b1_merged = sum(c["merged_count"] for c in clusters)
    companion = sum(1 for c in clusters if c["relation"] == "companion")

    # evidence coverage
    verified = sum(1 for b in bundles if any(h.get("quote_verified") for h in b["record_result"]["hits"]))
    evidence_b1 = round(verified / len(bundles), 3) if bundles else 0.0

    from rank import jaccard

    return {
        "kind": "local_self_contrast",
        "not_platform_whiteboard": True,
        "note": "同一本地案例上两种策略的差异计数；没有标注标准时不做准确率声明；不是平台白板。",
        "reproduce": "python3 scripts/contrast.py --input <input_dir> --result <result.json> --out contrast.json",
        "records_total": len(records),
        "title_traps": {"count": len(title_trap_ids), "b0_top10": b0_top10_traps, "b1_top10": b1_top10_traps, "doc_ids": sorted(title_trap_ids)},
        "decision_flips": flips,
        "identical_decisions": identical,
        "topk_overlap": {"k": k, "jaccard": jaccard(b0_top10, core_ids)},
        "duplicates": {"b0_merged": b0_merged, "b1_merged": b1_merged, "companion": companion},
        "evidence_coverage": {"b0": 0.0, "b1": evidence_b1},
        "review_items": {"b0": len(records), "b1": len(queue)},
        "b0_top10": b0_top10,
        "b1_topk": core_ids,
        "b2_model": _b2_block(keyword_decisions, model_decisions),
    }


def _b0_exact_duplicates(records: list[dict[str, Any]]) -> int:
    seen: set[str] = set()
    dup = 0
    for rec in records:
        doi = norm_doi(rec.get("_doi"))
        key = f"doi:{doi}" if doi else f"t:{title_key(rec.get('_title'))}"
        if key in seen:
            dup += 1
        else:
            seen.add(key)
    return dup


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Local B0 vs B1 contrast counts for a screened batch.")
    p.add_argument("--input", type=Path, default=Path("/input"))
    p.add_argument("--result", type=Path, default=None, help="result.json written by run.py (optional)")
    p.add_argument("--out", type=Path, default=Path("contrast.json"))
    args = p.parse_args(argv)

    input_root = args.input
    case_path = input_root / "case.json"
    if not case_path.is_file():
        print(json.dumps({"kind": "not_run", "note": "case.json missing"}, ensure_ascii=False, indent=2))
        return 0
    case = json.loads(case_path.read_text(encoding="utf-8-sig"))
    import criteria as criteria_mod
    import parse_input

    task_text = ""
    tp = input_root / "task.md"
    if tp.is_file():
        task_text, _ = parse_input.read_text_with_encoding(tp)
    criteria, info, _ = criteria_mod.extract_criteria(case, task_text)
    errors: list[dict[str, Any]] = []
    files = discover_files(case, case_path, input_root)
    records, _ = load_records(files, case, case_path, errors)
    from finalize import doc_id
    from normalize import year_of, text_of, record_field, VENUE_KEYS, AUTHOR_KEYS, DOI_KEYS

    for i, rec in enumerate(records, start=1):
        rec["_doc_id"] = doc_id(rec, i)
        rec["_title"] = text_of(rec, *TITLE_KEYS)
        rec["_doi"] = text_of(rec, *DOI_KEYS)
        rec["_year"] = year_of(rec)
        rec["_venue"] = str(record_field(rec, *VENUE_KEYS) or "")
        rec["_authors"] = record_field(rec, *AUTHOR_KEYS)
    # lightweight bundles require full pipeline; fall back to contrast via run.py outputs when result.json given
    from profile import profile_record

    for rec in records:
        rec["_profile"] = profile_record(rec, str(rec.get("_source_path")))
    from criteria import synonym_expansions
    from conflict import adjudicate_conflicts
    import match as match_mod
    import tier as tier_mod
    import rank as rank_mod

    terms_table = synonym_expansions(criteria, case)
    question_type = "synthesis" if criteria_mod.question_wants_synthesis(criteria, info["research_question"]) else "original"
    no_criteria = len(criteria) == 0
    bundles = []
    for rec in records:
        base = f"{Path(rec['_source_path']).as_posix()}#{rec.get('_source_pointer') or '$'}"
        mr = match_mod.match_record(rec, criteria, terms_table, rec["_profile"], base)
        conflict, _ = adjudicate_conflicts(rec)
        unresolved = bool(conflict and conflict["final_decision"] == "pending")
        ti = tier_mod.assign_tier(mr, criteria, rec["_profile"], question_type, unresolved, no_criteria)
        meta = {"doi": rec["_doi"], "year": rec["_year"], "venue": rec["_venue"], "authors": rec["_authors"]}
        sr = rank_mod.compute_score(mr, criteria, rec["_profile"], (info["year_from"], info["year_to"]), question_type, meta)
        bundles.append({"doc_id": rec["_doc_id"], "tier": ti["tier"], "decision": ti["decision"], "score": sr["score"], "record_result": mr, "candidate": {"flags": ["title_trap"] if mr["title_traps"] else [], "rank": None}})
    rank_res = rank_mod.rank_docs(bundles, min(10, max(0, len(records))))
    for b, rb in zip(bundles, rank_res["ranked"]):
        b["rank"] = rb["rank"]
    # reuse queue length estimate
    queue_len = sum(1 for b in bundles if b["tier"] == "E_pending" or any(h.get("state") == "unknown" for h in b["record_result"]["hits"]))
    out = run_contrast(case, info, records, bundles, [None] * queue_len, rank_res["ranking_rules"]["k"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def discover_files(case: dict[str, Any], case_path: Path, input_root: Path) -> list[Path]:
    from parse_input import discover_json_files

    return discover_json_files(case, case_path, input_root)


def load_records(files: list[Path], case: dict[str, Any], case_path: Path, errors: list[dict[str, Any]]):
    from parse_input import load_records as _lr

    return _lr(files, case, case_path, errors)


if __name__ == "__main__":
    raise SystemExit(main())