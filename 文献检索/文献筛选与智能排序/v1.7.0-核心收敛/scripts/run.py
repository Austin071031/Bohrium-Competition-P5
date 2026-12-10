#!/usr/bin/env python3
"""Screen and rank local candidate literature; write /app/output/result.json.

Orchestrates: parse -> criteria -> profile -> three-value match -> conflict ->
tier -> score -> dedup -> rank -> stability -> review queue -> contrast ->
assemble.  Always writes a result.json; never calls the network; never invents
papers or answers.

The CLI keeps the parent interface (--input / --case / --work / --output), and
the package name literature-screen-rank is unchanged.
"""

from __future__ import annotations

import argparse
import json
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
import finalize
import match as match_mod
import profile as profile_mod
import rank as rank_mod
import tier as tier_mod
import stability as stability_mod
from conflict import adjudicate_conflicts, label_fixture_note
from dedup import cluster_records, unique_studies

CONTENT_FIELDS = ("检索结果", "证据记录", "状态说明")
QUESTION_SYNTHESIS_MARKERS = ("systematic review", "meta-analysis", "meta analysis", "evidence synthesis", "系统综述", "meta 分析", "证据综合", "荟萃分析")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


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
            "codebook_version": "1.1.0-判据分层",
            "criteria_source": [],
            "quote_verification": {"checked": 0, "verified": 0, "failed": 0},
            "duplicate_clusters": [],
            "conflicts": [],
            "stability_checks": {"variants": [], "checked": 0, "fragile": 0, "by_doc": []},
            "contrast": {"kind": "not_run"},
            "recheck": {"command": "python3 scripts/recheck.py --result /app/output/result.json --input /input", "result": None},
        },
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


def run(input_root: Path, work: Path, output: Path) -> dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    if output.suffix.lower() != ".json":
        output = output / "result.json"
    output.parent.mkdir(parents=True, exist_ok=True)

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

    # ---- early partial shell (contract always lands) ----
    shell = _shell_payload(case_id, case, uncertainty, limits, change_records)
    write_json(output, shell)
    write_json(work / "result.preview.json", shell)

    files = discover_json_files(case, opened_path, input_root)
    records, sources = load_records(files, case, opened_path, errors)
    records = prepare_records(records, errors)

    # ---- criteria ----
    criteria, info, crit_uncertainty = criteria_mod.extract_criteria(case, task_text)
    uncertainty.extend(crit_uncertainty)
    answer_notes = finalize._existing_answer_note(case)
    for note in answer_notes:
        uncertainty.append({"item": "answer_field", "code": "answer_ignored", "reason": note})

    # ---- profiles ----
    for rec in records:
        base = f"{rel_locator(Path(rec['_source_path']), input_root)}#{rec.get('_source_pointer') or '$'}"
        rec["_base_locator"] = base
        rec["_profile"] = profile_mod.profile_record(rec, base)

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
    for rec in records:
        match_res = match_mod.match_record(rec, criteria, terms_table, rec["_profile"], rec["_base_locator"])
        rec["_match"] = match_res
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
        meta = {
            "doi": rec["_doi"] if doi_valid(rec["_doi"]) else "",
            "year": rec["_year"],
            "venue": rec["_venue"],
            "authors": rec["_authors"],
        }
        score_res = rank_mod.compute_score(match_res, criteria, rec["_profile"], (info["year_from"], info["year_to"]), question_type, meta)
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

    # ---- contrast ----
    import contrast as contrast_mod

    contrast_out = contrast_mod.run_contrast(case, info, records, bundles, queue, k)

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
    content["证据记录"] = {
        "codebook_version": "1.1.0-判据分层",
        "criteria_source": sorted({c["source"] for c in criteria}),
        "quote_verification": quote_stats,
        "duplicate_clusters": clusters,
        "conflicts": conflicts_out,
        "stability_checks": stability,
        "contrast": contrast_out,
        "recheck": {"command": "python3 scripts/recheck.py --result /app/output/result.json --input /input", "result": None},
    }
    not_completed: list[str] = []
    if no_criteria:
        not_completed.append("未从输入推导出判据，分层仅按基础规则")
    excluded_ratio = counts["exclude"] / counts["records_total"] if counts["records_total"] else 0
    pending_ratio = counts["pending"] / counts["records_total"] if counts["records_total"] else 0
    # A high exclusion rate is normal for a real search (most hits miss scope).
    # What deserves a human is an exclusion that cites no source text.
    unquoted_exclude = [c["doc_id"] for c in candidates_out if c["decision"] == "exclude" and not c.get("exclusion_quote")]
    if counts["exclude"] and len(unquoted_exclude) / counts["exclude"] > 0.5:
        not_completed.append("排除条目缺少引文支撑，建议人工抽查 E 类判据")
        uncertainty.append({"item": "unquoted_exclusions", "code": "unquoted_exclusion_rate", "reason": f"{len(unquoted_exclude)}/{counts['exclude']} 条排除无引文，提示 E 类判据可能过宽"})
    if pending_ratio > 0.4:
        not_completed.append("待定比例偏高，检查 required 判据是否过宽")
        uncertainty.append({"item": "pending_rate", "code": "high_pending_rate", "reason": f"待定比例 {pending_ratio:.0%} > 40%，提示 required 判据可能过宽"})
    if not effort["under_limit"]:
        not_completed.append("复核队列超过目标上限，人工需检查判据与阈值")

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

    content["状态说明"] = {
        "completed": ["全记录筛选", "判据分层", "排序", "版本族合并", "冲突裁定", "稳定性审计"],
        "not_completed": sorted(set(not_completed)),
        "empty_input": len(records) == 0,
        "missing_metadata": missing_meta,
        "input_conflicts": [{"conflict_id": c["conflict_id"], "doc_id": c["doc_id"], "resolution": c["resolution"]} for c in conflicts_out],
        "access_limits": [],
        "interface_errors": [e for e in errors if e.get("kind") == "interface"],
        "record_errors": [e for e in errors if e.get("kind") == "record"],
        "input_fixtures": input_fixtures,
        "limits": [
            "有限本地快照，不声称全局召回",
            "不做全文阅读与双人独立筛选",
            "输入含对照字段时已忽略（gold/expected/whiteboard）" if answer_notes else "无对照字段注入",
        ],
    }

    summary = finalize.build_summary(candidates_out, criteria, quote_stats, [c for c in clusters if c["relation"] != "singleton"], stability, queue, k, len(records))
    summary["conflicts"] = len(conflicts_out)
    summary["unique_studies"] = counts["unique_studies"]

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

    status = "empty" if not records else ("success" if not problems and not not_completed else "partial")
    reason_parts: list[str] = []
    if not records:
        reason_parts.append("local inputs were read but no candidate records were found; nothing was invented")
    elif problems:
        reason_parts.append("screening finished with verification issues: " + "; ".join(problems))
    elif not_completed:
        reason_parts.append("screening finished; " + "; ".join(not_completed))
    else:
        reason_parts.append("all local records were screened, tiered, ranked and verified from files on disk")
    status_reason = "; ".join(reason_parts)

    output_contract = _build_contract(case, content, uncertainty)

    payload: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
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
    write_json(output, payload)
    write_json(work / "result.preview.json", payload)
    return payload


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


def _shell_payload(case_id: str, case: dict[str, Any], uncertainty: list[dict[str, Any]], limits: list[str], change_records: list[dict[str, Any]]) -> dict[str, Any]:
    content = empty_content()
    output_contract = _build_contract(case, content, uncertainty)
    return {
        "case_id": case_id,
        "status": "partial",
        "status_reason": "inputs parsed; full screening pending",
        "outcome": "partial",
        "output_contract": output_contract,
        "summary": {},
        "sources": [],
        "uncertainty": uncertainty,
        "change_records": change_records,
        "limits": limits,
    }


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
    p = argparse.ArgumentParser(description="Screen and rank local candidates (three-value criteria grid); write result.json.")
    p.add_argument("--input", type=Path, default=Path("/input"), help="Directory that contains case.json and task.md")
    p.add_argument("--case", type=Path, default=None, help="Override path to case.json; input root defaults to its parent")
    p.add_argument("--input-root", type=Path, default=None)
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output/result.json"))
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.case is not None:
        input_root = args.input_root or args.case.parent
    else:
        input_root = args.input_root or args.input
    try:
        payload = run(input_root, args.work, args.output)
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
        write_json(output, fallback)
        print(f"wrote fallback {output}: {exc}", file=sys.stderr)
        return 0
    out = args.output if args.output.suffix.lower() == ".json" else args.output / "result.json"
    print(f"wrote {out} status={payload.get('status')} case_id={payload.get('case_id')} records={payload.get('summary', {}).get('records_total', 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())