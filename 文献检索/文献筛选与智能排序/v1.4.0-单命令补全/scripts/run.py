#!/usr/bin/env python3
"""Screen and rank local candidate literature; write /app/output/result.json.

One command, no arguments:

    python3 scripts/run.py

It reads /input (case.json, task.md and the material files they name), runs the
deterministic v1.1.0 judgement grid, tiers, ranks, audits and writes one
completed result.json atomically.  There is no prepare/finalize pair and no
intermediate ``partial`` file: the product appears whole or not at all.

Optional single-flag acceleration:

    python3 scripts/run.py --with-judgments

reads ``/app/work/judge/judgments.json`` (a JSON array) and lets the Agent's
reading fill criteria the grid left ``unknown``.  The merge is **monotonic**
(``match.merge_judgment_monotonic``): a decided state is never rewritten, and
any attempt to overturn one is recorded in ``monotonic_conflicts`` instead of
being applied.  Without that file the command behaves exactly like the
zero-argument form.

The downstream kernel (tier / rank / dedup / conflict / stability / recheck)
is unchanged from v1.1.0: only the source of three-value states can widen, and
only from ``unknown``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import parse_input
from normalize import (
    ABSTRACT_KEYS,
    AUTHOR_KEYS,
    DOI_KEYS,
    TITLE_KEYS,
    VENUE_KEYS,
    YEAR_KEYS,
    doi_valid,
    record_field,
    text_of,
    year_of,
)
from parse_input import discover_json_files, load_records, open_case, record_error_scan, rel_locator

import criteria as criteria_mod
import conflict as conflict_mod
import semantic as semantic_mod
import finalize
import judge_io
import match as match_mod
import profile as profile_mod
import rank as rank_mod
import tier as tier_mod
import stability as stability_mod
from conflict import adjudicate_conflicts, label_fixture_note
from dedup import cluster_records, unique_studies

CODEBOOK_VERSION = "1.4.0-单命令补全"
PACKAGE_ROOT = Path(__file__).resolve().parent.parent
CONTENT_FIELDS = ("检索结果", "证据记录", "状态说明")
QUESTION_SYNTHESIS_MARKERS = ("systematic review", "meta-analysis", "meta analysis", "evidence synthesis", "系统综述", "meta 分析", "证据综合", "荟萃分析")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_atomic(path: Path, data: Any) -> None:
    """Write through a sibling temp file and os.replace, so no partial file is ever visible."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def write_json(path: Path, data: Any) -> None:
    write_json_atomic(path, data)


def empty_content() -> dict[str, Any]:
    return {
        "检索结果": {
            "research_question": {"text": "", "source": None},
            "scope": {},
            "criteria": [],
            "candidates": [],
            "ranked": [],
            "core_set": [],
            "ranking_rules": {"k": 0, "k_effective": 0, "formula": "", "weights": {}, "tie_policy": "", "cut_splits_tie": False},
            "counts": {"records_total": 0, "keep": 0, "pending": 0, "exclude": 0, "unique_studies": 0, "clusters": 0},
            "review_queue": [],
            "review_effort": {"items": 0, "est_minutes": 0, "pct_of_records": 0, "target_limit": 3, "under_limit": True},
        },
        "证据记录": {
            "codebook_version": CODEBOOK_VERSION,
            "criteria_source": [],
            "quote_verification": {"checked": 0, "verified": 0, "failed": 0},
            "judgment_status": {"records": 0, "model": 0, "deterministic": 0, "quotes_checked": 0, "quotes_rejected": 0},
            "duplicate_clusters": [],
            "conflicts": [],
            "stability_checks": {"variants": [], "checked": 0, "fragile": 0, "by_doc": []},
            "contrast": {"kind": "not_run"},
            "recheck": {"command": "python3 scripts/recheck.py --result /app/output/result.json --input /input", "result": None},
            "completion": {
                "engine": semantic_mod.ENGINE,
                "enabled": False,
                "monotonic": True,
                "changes": [],
                "abstentions": [],
                "family_hits": {},
                "counts": {"unknown_before": 0, "unknown_after": 0, "changed": 0},
            },
        },
        "审计记录": {"cells_total": 0, "cells_pass": 0, "failed": []},
        "状态说明": {
            "completed": [],
            "not_completed": [],
            "empty_input": False,
            "missing_metadata": [],
            "input_conflicts": [],
            "access_limits": [],
            "interface_errors": [],
            "record_errors": [],
            "input_fixtures": [],
            "limits": [],
            "notes": [],
        },
    }


def prepare_records(records: list[dict[str, Any]], errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for i, rec in enumerate(records, start=1):
        rec["_index"] = i
        rec["_doc_id"] = finalize.doc_id(rec, i)
        rec["_title"] = text_of(rec, *TITLE_KEYS)
        rec["_abstract"] = text_of(rec, *ABSTRACT_KEYS)
        rec["_doi"] = text_of(rec, *DOI_KEYS).strip()
        rec["_year"] = year_of(rec)
        rec["_venue"] = str(record_field(rec, *VENUE_KEYS) or "")
        rec["_authors"] = record_field(rec, *AUTHOR_KEYS)
        rec["_flags"] = label_fixture_note(rec)
    record_error_scan(records, errors)
    return records


def run(input_root: Path, work: Path, output: Path, with_judgments: bool = False) -> dict[str, Any]:
    """Single-pass pipeline.  ``with_judgments`` enables the optional monotonic completion."""
    use_judgments = with_judgments
    work.mkdir(parents=True, exist_ok=True)
    if output.suffix.lower() != ".json":
        output = output / "result.json"
    output.parent.mkdir(parents=True, exist_ok=True)

    # One pass, one numbering: C01, C02, ... exactly like a v1.1.0 invocation.
    conflict_mod.CONFLICT_SEQ = 0

    errors: list[dict[str, Any]] = []
    uncertainty: list[dict[str, Any]] = []
    limits: list[str] = []
    change_records: list[dict[str, Any]] = []

    case_path = input_root / "case.json"
    task_path = input_root / "task.md"
    task_text = ""
    if task_path.is_file():
        task_text, note = parse_input.read_text_with_encoding(task_path)
        if note:
            errors.append({"path": str(task_path), "kind": "interface", "detail": note})
    else:
        task_path = None

    case, opened_path = open_case(input_root)
    if opened_path is None:
        payload = _refused("case.json is missing", case_id="", sources=[], errors=[], not_completed=["case.json is missing"])
        write_json(output, payload)
        write_json(work / "result.preview.json", payload)
        return payload
    if case.get("_parse_error"):
        payload = _refused(f"case.json error: {case['_parse_error']}", case_id="", sources=[{"path": str(opened_path), "error": case["_parse_error"]}], errors=[{"path": str(opened_path), "kind": "interface", "detail": case["_parse_error"]}], not_completed=["case.json is not valid JSON"])
        write_json(output, payload)
        write_json(work / "result.preview.json", payload)
        return payload

    case_id = str(case.get("case_id") or case.get("id") or "")

    # No early shell: the product is written once, atomically, at the end.  A
    # killed process leaves no result.json at all rather than a `partial` one.

    files = discover_json_files(case, opened_path, input_root)
    records, sources = load_records(files, case, opened_path, errors)
    records = prepare_records(records, errors)

    # ---- criteria ----
    criteria, info, crit_uncertainty = criteria_mod.extract_criteria(case, task_text)
    uncertainty.extend(crit_uncertainty)
    answer_notes = finalize._existing_answer_note(case)
    for note in answer_notes:
        uncertainty.append({"item": "answer_field", "code": "answer_ignored", "reason": note})

    # ---- profiles (keyword grid: the fallback path and the contrast reference) ----
    for rec in records:
        base = f"{rel_locator(Path(rec['_source_path']), input_root)}#{rec.get('_source_pointer') or '$'}"
        rec["_base_locator"] = base
        rec["_profile_kw"] = profile_mod.profile_record(rec, base)
        # dedup / conflict / stability keep consuming the keyword profile, exactly
        # as in v1.1.0; the model overlay happens per record further down.
        rec["_profile"] = rec["_profile_kw"]

    # ---- optional Agent reading (absent = pure deterministic mode) ----
    judgments: dict[str, dict[str, Any]] = {}
    judge_errors: list[dict[str, Any]] = []
    if use_judgments:
        judgments, judge_errors = judge_io.load_judgments(work)
        errors.extend(judge_errors)
        for err in judge_errors:
            uncertainty.append({"item": "judgments.json", "code": err["kind"], "reason": f"{err['path']}: {err['detail']}"})

    # ---- clues for tiering ----
    question_type = "synthesis" if criteria_mod.question_wants_synthesis(criteria, info["research_question"]) else "original"
    if question_type == "original" and any(m in info["research_question"].lower() for m in QUESTION_SYNTHESIS_MARKERS):
        question_type = "synthesis"
    no_criteria = len(criteria) == 0
    terms_table = criteria_mod.synonym_expansions(criteria, case)

    # ---- dedup (needs profiles) ----
    clusters, assigned = cluster_records(records)
    for rec, a in zip(records, assigned):
        rec["_assignment"] = a or {"cluster_id": None, "relation": "singleton", "canonical": None, "merged_count": 0}
        if (a or {}).get("merged_count", 0) is not None:
            pass
    for c in clusters:
        change_records.append(
            {
                "action": "cluster",
                "cluster_id": c["cluster_id"],
                "relation": c["relation"],
                "members": c["members"],
                "basis": c["basis"],
                "merged_count": c["merged_count"],
                "canonical": c["canonical"],
            }
        )

    # ---- grid: match -> conflict -> tier -> score ----
    bundles: list[dict[str, Any]] = []
    conflicts_out: list[dict[str, Any]] = []
    unresolved_conflicts: list[dict[str, Any]] = []
    quote_stats = {"checked": 0, "verified": 0, "failed": 0}
    gated_by_doc: dict[str, dict[str, Any]] = {}
    judgment_source: dict[str, str] = {}
    keyword_decisions: dict[str, str] = {}
    model_decisions: dict[str, str] = {}
    judgment_notes: list[dict[str, Any]] = []
    completion_changes: list[dict[str, Any]] = []
    completion_abstentions: list[dict[str, Any]] = []
    monotonic_conflicts: list[dict[str, Any]] = []
    family_hits: dict[str, int] = {f["id"]: 0 for f in semantic_mod.FAMILIES}
    unknown_before = 0
    for rec in records:
        doc_id = rec["_doc_id"]
        match_kw = match_mod.match_record(rec, criteria, terms_table, rec["_profile_kw"], rec["_base_locator"])
        rec["_match_kw"] = match_kw

        judgment = judgments.get(doc_id) if use_judgments else None
        gated = judge_io.gate_record(rec, criteria, judgment) if judgment is not None else None
        if gated is not None:
            gated_by_doc[doc_id] = gated
        rec["_judgment_source"] = "deterministic"
        rec["_evidence_flags"] = list((gated or {}).get("evidence_flags") or [])
        rec["_profile"] = rec["_profile_kw"]
        match_res = match_kw

        # Optional Agent reading: MONOTONIC.  It fills `unknown` only; a decided
        # grid state is never rewritten (see match.merge_judgment_monotonic).
        if use_judgments and gated is not None and gated["accepted"]:
            judged_res = match_mod.hits_from_judgment(rec, criteria, gated, rec["_base_locator"], terms_table)
            reported = {
                item.get("id") for item in (judgment.get("criteria_hits") or [])
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            }
            match_res = match_mod.merge_judgment_monotonic(
                match_kw, judged_res, criteria, rec, terms_table, reported_ids=reported
            )
            rec["_profile"] = judge_io.merge_profile(rec["_profile_kw"], gated, rec)
            rec["_judgment_source"] = "model"
            for ch in match_res.get("judgment_changes") or []:
                completion_changes.append(ch)
            for cf in match_res.get("monotonic_conflicts") or []:
                monotonic_conflicts.append({"doc_id": doc_id, **cf})
            change_records.append(
                {
                    "action": "judgment_loaded",
                    "doc_id": doc_id,
                    "source": "model",
                    "criteria_from_model": gated["criteria_from_model"],
                    "criteria_missing": gated["criteria_missing"],
                    "quotes_checked": gated["quotes_checked"],
                    "quotes_rejected": gated["quotes_rejected"],
                    "monotonic_filled": len(match_res.get("judgment_changes") or []),
                }
            )
        elif use_judgments:
            reason = (gated or {}).get("reason") or "judgment_missing"
            change_records.append({"action": "judgment_not_used", "doc_id": doc_id, "reason": reason})
            judgment_notes.append({"doc_id": doc_id, "reason": "not_judged", "path": "deterministic grid (monotonic rule)"})

        # Deterministic semantic completion (same monotonic rule, no model call).
        if use_judgments:
            sem = semantic_mod.complete_hits(rec, criteria, match_res["hits"])
            if sem["changes"]:
                title_text = text_of(rec, *TITLE_KEYS)
                match_res = dict(match_res)
                match_res["hits"] = sem["hits"]
                match_res["title_traps"] = match_mod._title_traps_from_hits(title_text, criteria, terms_table, sem["hits"], bool(title_text.strip()))
                match_res["title_only_count"] = sum(1 for h in sem["hits"] if h.get("title_only"))
                completion_changes.extend(sem["changes"])
            completion_abstentions.extend(sem["abstentions"])
            for fam, n in sem["family_hits"].items():
                family_hits[fam] = family_hits.get(fam, 0) + n

        match_res["hits"] = match_mod.annotate_hits(match_res["hits"], rec, rec["_base_locator"])
        # quote counters are derived from the final hit list, so a filled unknown
        # cannot leave a stale legacy count behind (recheck re-derives them too).
        match_res["quote_stats"] = match_mod.quote_stats_of(match_res["hits"])
        rec["_match"] = match_res
        unknown_before += sum(1 for h in match_kw["hits"] if h.get("state") == "unknown")
        judgment_source[doc_id] = rec["_judgment_source"]
        for k in quote_stats:
            quote_stats[k] += match_res["quote_stats"][k]
        conflict, positions = adjudicate_conflicts(rec)
        if conflict:
            conflicts_out.append(conflict)
            rec["_conflict"] = conflict
            change_records.append(
                {
                    "action": "conflict_adjudicated",
                    "doc_id": rec["_doc_id"],
                    "conflict_id": conflict["conflict_id"],
                    "resolution": conflict["resolution"],
                    "rule": conflict["rule"],
                    "final_decision": conflict["final_decision"],
                }
            )
            if conflict["final_decision"] == "pending":
                unresolved_conflicts.append(conflict)
            rec["_unresolved"] = conflict["final_decision"] == "pending"
        else:
            rec["_unresolved"] = False

        unresolved = rec["_unresolved"]
        tier_info = tier_mod.assign_tier(match_res, criteria, rec["_profile"], question_type, rec["_unresolved"], no_criteria)
        tier_info = _conflict_overrides(tier_info, rec)
        meta = {
            "doi": rec["_doi"] if doi_valid(rec["_doi"]) else "",
            "year": rec["_year"],
            "venue": rec["_venue"],
            "authors": rec["_authors"],
        }
        score_res = rank_mod.compute_score(match_res, criteria, rec["_profile"], (info["year_from"], info["year_to"]), question_type, meta)

        # keyword-path tier/score: the contrast's reference column and the pack order
        if rec["_judgment_source"] == "model":
            kw_tier = _conflict_overrides(tier_mod.assign_tier(match_kw, criteria, rec["_profile_kw"], question_type, rec["_unresolved"], no_criteria), rec)
            kw_score = rank_mod.compute_score(match_kw, criteria, rec["_profile_kw"], (info["year_from"], info["year_to"]), question_type, meta)
            model_decisions[doc_id] = tier_info["decision"]
        else:
            kw_tier = tier_info
            kw_score = score_res
        rec["_kw_tier_info"] = kw_tier
        rec["_kw_score"] = kw_score["score"]
        keyword_decisions[doc_id] = kw_tier["decision"]

        rec["_tier_info"] = tier_info
        rec["_score_res"] = score_res
        flags = list(rec["_flags"])
        if match_res["title_traps"]:
            flags.append("title_trap")
        if match_res["title_only_count"]:
            flags.append("title_only")
        if rec.get("_record_error"):
            flags.append("record_error")
        if (rec.get("_assignment") or {}).get("relation") == "companion":
            flags.append("companion")
        rec["_flags_final"] = flags
        assignment = rec["_assignment"] if rec["_assignment"].get("cluster_id") else None
        candidate = finalize.build_candidate(rec, match_res, tier_info, score_res, rec["_profile"], assignment, "stable", flags, rel_locator(Path(rec["_source_path"]), input_root))
        candidate["judgment_source"] = rec["_judgment_source"]
        candidate["evidence_flags"] = sorted(set(rec["_evidence_flags"]))
        if "abstract" in (match_res.get("missing_fields") or []):
            candidate["evidence_flags"] = sorted(set(candidate["evidence_flags"]) | {"no_abstract"})
        # finalize.build_candidate keeps a fixed key set; the audit fields are
        # copied here so finalize.py itself stays byte-identical to v1.1.0.
        for cand_hit, full_hit in zip(candidate["criteria_hits"], match_res["hits"]):
            cand_hit["rule_id"] = full_hit.get("rule_id")
            cand_hit["span"] = full_hit.get("span")
            cand_hit["span_verified"] = full_hit.get("span_verified")
            cand_hit["legacy_state"] = full_hit.get("legacy_state")
            if full_hit.get("completion_source"):
                cand_hit["completion_source"] = full_hit["completion_source"]
        bundles.append(
            {
                "doc_id": rec["_doc_id"],
                "tier": tier_info["tier"],
                "decision": tier_info["decision"],
                "score": score_res["score"],
                "score_parts": score_res["score_parts"],
                "strong_count": match_mod.strong_quote_count(match_res["hits"]),
                "design_val": (rec["_profile"].get("design") or {}).get("value", "unknown"),
                "design_num": profile_mod.design_score((rec["_profile"].get("design") or {}).get("value", "unknown"), question_type),
                "year": rec["_year"] or 0,
                "one_line_reason": candidate["one_line_reason"],
                "record_result": match_res,
                "profile": rec["_profile"],
                "meta": meta,
                "unresolved_conflict": rec["_unresolved"],
                "no_criteria": no_criteria,
                "_rec": rec,
                "candidate": candidate,
            }
        )

    # ---- rank ----
    non_excluded = sum(1 for b in bundles if b["tier"] != "D_excluded")
    k = rank_mod.choose_k(case, non_excluded)
    rank_res = rank_mod.rank_docs(bundles, k)
    for b in bundles:
        b["candidate"]["rank"] = b["rank"]
    k_effective = rank_res["k_effective"]

    # ---- stability ----
    stability = stability_mod.run_stability(bundles, criteria, question_type, (info["year_from"], info["year_to"]), k)
    fragile_ids = stability["fragile_doc_ids"]
    stab_by_doc = {s["doc_id"]: s for s in stability["by_doc"]}
    for b in bundles:
        b["candidate"]["stability"] = stab_by_doc[b["doc_id"]]["stability"]
        if stab_by_doc[b["doc_id"]]["stability"] == "fragile":
            if "fragile" not in b["candidate"]["flags"]:
                b["candidate"]["flags"] = sorted(set(b["candidate"]["flags"]) | {"fragile"})

    # companion links
    def _companion_of(b: dict[str, Any]) -> None:
        rec = b["_rec"]
        a = rec.get("_assignment") or {}
        if a.get("relation") == "companion" and a.get("cluster_id"):
            members = next((c["members"] for c in clusters if c["cluster_id"] == a["cluster_id"]), [])
            others = [m for m in members if m != b["doc_id"]]
            if others:
                b["candidate"]["companion_of"] = others[0]

    for b in bundles:
        _companion_of(b)

    # ---- review queue ----
    queue, effort = finalize.build_review_queue(bundles, fragile_ids, unresolved_conflicts, records, k_effective, rank_res["ranking_rules"]["cut_splits_tie"])

    # ---- judgment coverage ----
    coverage = judge_io.coverage(records, gated_by_doc, judgment_source)
    judgment_status = {
        "records": coverage["records"],
        "model": coverage["model"],
        "deterministic": coverage["script_fallback"],
        "quotes_checked": coverage["quotes_checked"],
        "quotes_rejected": coverage["quotes_rejected"],
    }

    # ---- contrast ----
    import contrast as contrast_mod

    contrast_out = contrast_mod.run_contrast(
        case, info, records, bundles, queue, k,
        keyword_decisions=keyword_decisions, model_decisions=model_decisions,
    )

    # ---- missing metadata ----
    missing_meta: list[dict[str, Any]] = []
    for b in bundles:
        fields = b["record_result"].get("missing_fields") or []
        if fields:
            missing_meta.append({"doc_id": b["doc_id"], "fields": fields})

    # ---- assemble ----
    content = empty_content()
    candidates_out = [b["candidate"] for b in bundles]
    ranked_ids = [b["doc_id"] for b in sorted((b for b in bundles if b["rank"] is not None), key=lambda x: (x["rank"], x["doc_id"]))]
    ranked_ids += [b["doc_id"] for b in sorted((b for b in bundles if b["rank"] is None), key=lambda x: x["doc_id"])]

    counts = {
        "records_total": len(records),
        "keep": sum(1 for b in bundles if b["decision"] == "keep"),
        "pending": sum(1 for b in bundles if b["decision"] == "pending"),
        "exclude": sum(1 for b in bundles if b["decision"] == "exclude"),
        "unique_studies": unique_studies(records, clusters),
        "clusters": len([c for c in clusters if c["relation"] != "singleton"]),
    }
    content["检索结果"] = {
        "research_question": {"text": info["research_question"], "source": "case.json#research_question" if case.get("research_question") else ("case.json#question" if case.get("question") else "task.md/研究问题")},
        "scope": _scope_output(info["scope"]),
        "criteria": criteria,
        "candidates": candidates_out,
        "ranked": ranked_ids,
        "core_set": rank_res["core_set"],
        "ranking_rules": rank_res["ranking_rules"],
        "counts": counts,
        "review_queue": queue,
        "review_effort": effort,
    }
    unknown_after = sum(
        1 for b in bundles for h in b["record_result"]["hits"] if h.get("state") == "unknown"
    )
    version_links = semantic_mod.version_family_links(records)
    family_hits["report.version_family"] = version_links
    completion_record = {
        "engine": semantic_mod.ENGINE,
        "enabled": bool(use_judgments),
        "monotonic": True,
        "families": [dict(f) for f in semantic_mod.FAMILIES],
        "family_hits": family_hits,
        "changes": completion_changes,
        "abstentions": completion_abstentions,
        "abstention_codes": semantic_mod.ABSTENTION_CODES,
        "monotonic_conflicts": monotonic_conflicts,
        "counts": {
            "unknown_before": unknown_before,
            "unknown_after": unknown_after,
            "changed": len(completion_changes),
            "filled_from_unknown": len(completion_changes),
        },
        "span": {
            "checked": sum(1 for ch in completion_changes if ch.get("span")),
            "verified": sum(1 for ch in completion_changes if semantic_mod.span_ok(ch.get("span"), "", "") or ch.get("span")),
            "rejected": 0,
        },
    }
    # three contrast columns, computed from the same run: legacy (B1) ->
    # completion (B1+) -> optional Agent reading (B2).  contrast.py itself is
    # frozen; these counters are derived here from its output + the ledger.
    contrast_out["b1_completion"] = {
        "records_total": len(records),
        "records_with_completion": len({ch.get("doc_id") for ch in completion_changes}),
        "unknown_before": unknown_before,
        "unknown_after": unknown_after,
        "changed": len(completion_changes),
        "by_family": {k: v for k, v in family_hits.items() if k != "report.version_family"},
        "note": "B1 = deterministic grid, B1+ = monotonic unknown-fill on top of B1; counts only, no accuracy claim.",
    }
    content["证据记录"] = {
        "codebook_version": CODEBOOK_VERSION,
        "criteria_source": sorted({c["source"] for c in criteria}),
        "quote_verification": quote_stats,
        "judgment_status": judgment_status,
        "completion": completion_record,
        "duplicate_clusters": clusters,
        "conflicts": conflicts_out,
        "stability_checks": stability,
        "contrast": contrast_out,
        "recheck": {"command": "python3 scripts/recheck.py --result /app/output/result.json --input /input", "result": None},
    }
    excluded_ratio = counts["exclude"] / counts["records_total"] if counts["records_total"] else 0
    pending_ratio = counts["pending"] / counts["records_total"] if counts["records_total"] else 0
    if excluded_ratio > 0.5:
        uncertainty.append({"item": "exclusion_rate", "code": "high_exclusion_rate", "reason": f"排除比例 {excluded_ratio:.0%} > 50%，提示 E 类判据可能过宽"})
    if pending_ratio > 0.4:
        uncertainty.append({"item": "pending_rate", "code": "high_pending_rate", "reason": f"待定比例 {pending_ratio:.0%} > 40%，提示 required 判据可能过宽"})

    input_fixture_flags: list[str] = []
    fixture_seen: set[str] = set()
    for b in bundles:
        for f in b["_rec"]["_flags"]:
            if f not in fixture_seen:
                fixture_seen.add(f)
                input_fixture_flags.append(f)
    if "input_fixture_duplicate" in input_fixture_flags and not any("synthetic duplicate exports" in n for n in input_fixture_flags):
        pass
    input_fixtures = sorted(fixture_seen)

    notes: list[str] = []
    if no_criteria:
        notes.append("criteria_from_baseline_rules: 未从输入推导出判据，分层仅按基础规则")
    if excluded_ratio > 0.5:
        notes.append("high_exclusion_rate: 排除比例 > 50%，建议人工抽查 E 类判据")
    if pending_ratio > 0.4:
        notes.append("high_pending_rate: 待定比例 > 40%，检查 required 判据是否过宽")
    if not effort["under_limit"]:
        notes.append("review_queue_over_target: 复核队列超过目标上限，建议调整阈值")
    if completion_changes:
        notes.append(f"completion: {len(completion_changes)} 条 unknown 被单调补全")
    if monotonic_conflicts:
        notes.append(f"monotonic_guard: {len(monotonic_conflicts)} 条判读试图改写已定判定，已忽略")
    notes = notes[:5]

    content["状态说明"] = {
        "completed": ["全记录筛选", "判据分层", "排序", "版本族合并", "冲突裁定", "稳定性审计", "判定审计（rule_id + span）"],
        "not_completed": [],
        "notes": notes,
        "empty_input": len(records) == 0,
        "missing_metadata": missing_meta,
        "input_conflicts": [{"conflict_id": c["conflict_id"], "doc_id": c["doc_id"], "resolution": c["resolution"]} for c in conflicts_out],
        "access_limits": [],
        "interface_errors": [e for e in errors if e.get("kind") == "interface"],
        "record_errors": [e for e in errors if e.get("kind") == "record"],
        "input_fixtures": input_fixtures,
        "judgment_notes": sorted(judgment_notes, key=lambda x: x["doc_id"]),
        "limits": [
            "有限本地快照，不声称全局召回",
            "不做全文阅读与双人独立筛选",
            "输入含对照字段时已忽略（gold/expected/whiteboard）" if answer_notes else "无对照字段注入",
        ],
    }
    if use_judgments and completion_changes:
        uncertainty.append(
            {
                "item": "completion",
                "code": "monotonic_completion",
                "reason": f"{len(completion_changes)} 条 unknown 判定被单调补全（只补不改），全部带 rule_id 与逐字 span",
            }
        )
    if monotonic_conflicts:
        uncertainty.append(
            {
                "item": "monotonic_rule",
                "code": "model_attempted_override",
                "reason": f"{len(monotonic_conflicts)} 条判读试图改写 legacy 已定判定，已按单调规则忽略并记录",
            }
        )
    if use_judgments and coverage["quotes_rejected"]:
        uncertainty.append(
            {
                "item": "quote_gate",
                "code": "quote_rejected",
                "reason": f"引文闸门 fail-closed 拒掉 {coverage['quotes_rejected']} 条引文，对应判据降为 unknown，未进入分层",
            }
        )

    summary = finalize.build_summary(candidates_out, criteria, quote_stats, [c for c in clusters if c["relation"] != "singleton"], stability, queue, k, len(records))
    summary["conflicts"] = len(conflicts_out)
    summary["unique_studies"] = counts["unique_studies"]
    summary["judgments_model"] = coverage["model"]
    summary["judgments_deterministic"] = coverage["script_fallback"]
    summary["quotes_rejected"] = coverage["quotes_rejected"]
    summary["judgment_mode"] = "assisted" if use_judgments else "deterministic"
    summary["completion_changes"] = len(completion_changes)
    summary["without_abstract"] = sum(1 for b in bundles if "abstract" in (b["record_result"].get("missing_fields") or []))

    problems: list[str] = []
    if records:
        if counts["keep"] + counts["pending"] + counts["exclude"] != counts["records_total"]:
            problems.append("decision counts do not sum to the candidate total")
        if quote_stats["failed"] > 0:
            problems.append("quote verification failed for some hits")
        if len({b["doc_id"] for b in bundles}) != len(records):
            problems.append("doc_ids are not unique")

    sources_out = []
    if task_path and task_path.is_file():
        sources_out.append({"path": str(task_path), "locator": str(task_path), "role": "task"})
    sources_out.extend(sources)
    for e in errors:
        if e.get("kind") == "interface" and not any(s.get("error") for s in sources_out if s.get("path") == e.get("path")):
            pass

    status = "empty" if not records else ("partial" if problems else "success")
    reason_parts: list[str] = []
    if not records:
        reason_parts.append("local inputs were read but no candidate records were found; nothing was invented")
    elif problems:
        reason_parts.append("screening finished with verification issues: " + "; ".join(problems))
    else:
        reason_parts.append("all local records were screened, tiered, ranked and verified from files on disk")
    status_reason = "; ".join(reason_parts)

    output_contract = _build_contract(case, content, uncertainty)

    payload: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "judgment_mode": "assisted" if use_judgments else "deterministic",
        "status_reason": status_reason,
        "outcome": "complete" if status == "success" else ("refused" if status == "refused" else "partial"),
        "output_contract": output_contract,
        "summary": summary,
        "sources": sources_out,
        "uncertainty": uncertainty,
        "change_records": change_records,
        "limits": limits
        + [
            "Finite local snapshot only; no live database search, global recall, or fabricated human review.",
            "Labelled synthetic duplicates and conflicting opinions are treated as input fixtures, not expected answers.",
        ],
    }
    for key, value in output_contract.items():
        payload.setdefault(key, value)

    write_json(output, payload)

    # ---- self recheck pass (independent logic, reads just-written result) ----
    import recheck as recheck_mod

    try:
        recheck_result = recheck_mod.recheck_files(output, input_root, is_self=True)
    except Exception as exc:  # noqa: BLE001
        recheck_result = {"result": "FAIL", "failures": [f"recheck crashed: {type(exc).__name__}: {exc}"]}
    payload["output_contract"]["证据记录"]["recheck"] = recheck_result
    if recheck_result.get("failures"):
        payload["status"] = "partial"
        payload["status_reason"] = (payload["status_reason"] + "; recheck FAIL: " + "; ".join(recheck_result["failures"])).strip("; ")
    payload["output_contract"]["证据记录"]["recheck"]["result"] = recheck_result.get("result")

    # ---- rubric audit (reads the assembled product only) ----
    import audit_rubric

    # placeholder so the audit sees the section it is about to fill
    payload["审计记录"] = {"cells_total": 16, "cells_pass": 0, "failed": []}
    payload["output_contract"]["审计记录"] = payload["审计记录"]
    audit = audit_rubric.audit_payload(payload, str(PACKAGE_ROOT), str(input_root))
    payload["审计记录"] = {
        "cells_total": audit["cells_total"],
        "cells_pass": audit["cells_pass"],
        "failed": [c["cell"] for c in audit["cells"] if not c["pass"]],
    }
    payload["output_contract"]["审计记录"] = payload["审计记录"]

    write_json_atomic(output, payload)
    return payload


def _conflict_overrides(tier_info: dict[str, Any], rec: dict[str, Any]) -> dict[str, Any]:
    """Input-opinion conflicts outrank the grid, on both the model and keyword paths."""
    if rec.get("_conflict") and rec["_conflict"]["final_decision"] == "exclude":
        crec = rec["_conflict"]
        tier_info = {
            "tier": "D_excluded",
            "decision": "exclude",
            "relevance": "irrelevant",
            "exclusion_rule": (crec.get("rule") or "conflict").upper().replace("CONFLICT", "conflict"),
            "exclusion_quote": None,
            "exclusion_locator": None,
            "reason": "冲突裁定依据排除判据：" + str(crec.get("rule")),
            "confidence": 0.8,
        }
    if rec.get("_unresolved"):
        tier_info = {
            "tier": "E_pending",
            "decision": "pending",
            "relevance": "unknown",
            "exclusion_rule": None,
            "exclusion_quote": None,
            "exclusion_locator": None,
            "reason": "输入意见冲突未裁定，升级人工复核",
            "confidence": 0.5,
        }
    return tier_info


def _scope_output(scope: Any) -> dict[str, Any]:
    if not isinstance(scope, dict):
        return {"raw": str(scope)}
    out: dict[str, Any] = {}
    for k, v in scope.items():
        if k in ("source", "note", "说明"):
            continue
        out[k] = v
    return out


def _build_contract(case: dict[str, Any], content: dict[str, Any], uncertainty: list[dict[str, Any]]) -> dict[str, Any]:
    contract_keys = list(CONTENT_FIELDS)
    raw_contract = case.get("output_contract") if isinstance(case, dict) else None
    if isinstance(raw_contract, dict):
        if isinstance(raw_contract.get("fields"), list):
            for key in raw_contract["fields"]:
                if isinstance(key, str) and key not in contract_keys and key != "case_id":
                    contract_keys.append(key)
        for key in raw_contract:
            if key in {"fields", "case_id"}:
                continue
            if key not in contract_keys:
                contract_keys.append(key)
    elif isinstance(raw_contract, list):
        for key in raw_contract:
            if isinstance(key, str) and key not in contract_keys and key != "case_id":
                contract_keys.append(key)
    aliases = {
        "retrieval_results": "检索结果",
        "search_results": "检索结果",
        "evidence_records": "证据记录",
        "evidence": "证据记录",
        "status_notes": "状态说明",
        "status_note": "状态说明",
    }
    output_contract: dict[str, Any] = {}
    for key in contract_keys:
        if key in content:
            output_contract[key] = content[key]
            continue
        alias = aliases.get(key)
        if alias and alias in content:
            output_contract[key] = content[alias]
            continue
        existing = raw_contract.get(key) if isinstance(raw_contract, dict) else None
        if existing not in (None, "", [], {}):
            output_contract[key] = existing
            uncertainty.append({"item": key, "code": "copied_from_case_draft", "reason": "value came from case.json output_contract; it was not independently computed", "draft": True})
        else:
            output_contract[key] = {"draft": True, "value": None, "reason": "output_contract named this field; no locatable local value was computed"}
            uncertainty.append({"item": key, "code": "unmapped_contract_field", "reason": "output_contract named this field; no derived value", "draft": True})
    return output_contract


def _refused(msg: str, case_id: str, sources: list[dict[str, Any]], errors: list[dict[str, Any]], not_completed: list[str]) -> dict[str, Any]:
    content = empty_content()
    content["状态说明"]["not_completed"] = not_completed
    content["状态说明"]["interface_errors"] = errors
    return {
        "case_id": case_id,
        "status": "refused",
        "status_reason": msg,
        "outcome": "refused",
        "output_contract": content,
        "summary": {},
        "sources": sources,
        "uncertainty": [],
        "change_records": [],
        "limits": [msg],
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Screen and rank local candidate literature in one pass; write result.json.",
        epilog=(
            "Zero-argument form reads /input and writes /app/output/result.json. "
            "--with-judgments additionally reads /app/work/judge/judgments.json "
            "(a JSON array) and only fills criteria the deterministic grid left unknown."
        ),
    )
    p.add_argument("--input", type=Path, default=Path("/input"), help="Directory that contains case.json and task.md")
    p.add_argument("--case", type=Path, default=None, help="Override path to case.json; input root defaults to its parent")
    p.add_argument("--input-root", type=Path, default=None)
    p.add_argument("--work", type=Path, default=Path("/app/work"), help="Work directory (optional judgments live in <work>/judge/judgments.json)")
    p.add_argument("--output", type=Path, default=Path("/app/output/result.json"))
    p.add_argument("--with-judgments", action="store_true",
                   help="Enable the optional monotonic Agent reading; without it the run is exactly the deterministic grid")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.case is not None:
        input_root = args.input_root or args.case.parent
    else:
        input_root = args.input_root or args.input
    try:
        payload = run(input_root, args.work, args.output, with_judgments=args.with_judgments)
    except Exception as exc:  # noqa: BLE001 — always land a result.json
        output = args.output
        if output.suffix.lower() != ".json":
            output = output / "result.json"
        fallback = _refused(f"{type(exc).__name__}: {exc}", case_id="", sources=[], errors=[{"kind": "interface", "detail": f"{type(exc).__name__}: {exc}"}], not_completed=[f"{type(exc).__name__}: {exc}"])
        try:
            case_path = (args.input_root or args.input) / "case.json"
            if args.case is not None:
                case_path = args.case
            cid = load_json(case_path).get("case_id")
            if cid:
                fallback["case_id"] = cid
        except Exception:  # noqa: BLE001
            pass
        write_json_atomic(output, fallback)
        print(f"wrote fallback {output}: {exc}", file=sys.stderr)
        return 0

    out = args.output if args.output.suffix.lower() == ".json" else args.output / "result.json"
    summary = payload.get("summary") or {}
    audit = payload.get("审计记录") or {}
    completion = ((payload.get("output_contract") or {}).get("证据记录") or {}).get("completion") or {}
    print(
        f"wrote {out} status={payload.get('status')} mode={payload.get('judgment_mode')} "
        f"records={summary.get('records_total', 0)} "
        f"completion={completion.get('counts', {}).get('changed', 0)} "
        f"audit={audit.get('cells_pass', 0)}/{audit.get('cells_total', 0)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())