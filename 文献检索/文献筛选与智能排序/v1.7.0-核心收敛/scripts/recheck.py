#!/usr/bin/env python3
"""Independent re-check of a result.json against its input.

Reads ONLY result.json + input files (never re-runs run.py).  Four checks:

  1. every quote is a substring of the field its locator points to
  2. score is recomputed from score_parts with the public weights (diff > 0.01 FAIL)
  3. the five-tier rules are replayed from recorded criteria_hits and compared
     with the recorded tier/decision
  4. counts identities and the core_set k / tie rules hold

All PASS -> exit 0 and result "PASS"; any FAIL -> exit 1 and a failures list.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from normalize import norm_ws


def _field_by_locator(locator: str, input_root: Path) -> str | None:
    """Resolve '<relpath>#<pointer>.<field>' (optionally '#chars=a-b') to the raw field text."""
    if not locator or "#" not in locator:
        return None
    path_part = locator.split("#", 1)[0]
    ptr_part = locator.split("#", 1)[1]
    field = None
    if "#chars=" in ptr_part:
        ptr_part = ptr_part.split("#chars=", 1)[0]
    m = re.match(r"^(.*)\.(abstract|title)$", ptr_part)
    if m:
        ptr_part = m.group(1)
        field = m.group(2)
    elif ptr_part in ("abstract", "title"):
        field = ptr_part
        ptr_part = "$"

    path = Path(path_part)
    if not path.is_absolute():
        path = input_root / path_part
    if not path.is_file():
        return None

    if path.suffix.lower() == ".jsonl":
        obj = _jsonl_object(path, ptr_part)
    elif path.suffix.lower() in (".csv", ".tsv"):
        obj = _csv_row(path, ptr_part)
    else:
        try:
            obj = json.loads(path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, OSError):
            try:
                obj = json.loads(path.read_text(encoding="gb18030"))
            except (json.JSONDecodeError, OSError):
                return None
        obj = _navigate(obj, ptr_part)
    if not isinstance(obj, dict):
        return None
    if field == "abstract":
        return str(obj.get("abstract") or obj.get("摘要") or obj.get("summary") or "")
    if field == "title":
        return str(obj.get("title") or obj.get("标题") or obj.get("article_title") or "")
    return None


def _jsonl_object(path: Path, pointer: str) -> Any:
    m = re.match(r"^line\[(\d+)\]$", pointer)
    if not m:
        return None
    idx = int(m.group(1))
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    if idx - 1 >= len(lines) or idx < 1:
        return None
    try:
        return json.loads(lines[idx - 1])
    except json.JSONDecodeError:
        return None


def _csv_row(path: Path, pointer: str) -> Any:
    import csv
    import io

    m = re.match(r"^csv_row\[(\d+)\]$", pointer)
    if not m:
        return None
    idx = int(m.group(1))
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    rows = list(csv.DictReader(io.StringIO(text)))
    if idx - 2 < 0 or idx - 2 >= len(rows):
        return None
    return {k.strip(): v for k, v in rows[idx - 2].items() if k}


def _navigate(obj: Any, pointer: str) -> Any:
    if pointer in ("$", ""):
        return obj
    current = obj
    for part in re.split(r"(?<=[\w\]])\.(?=[A-Za-z])", pointer):
        part = part.strip()
        if not part:
            continue
        idx = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\[(\d+)\]$", part)
        if idx:
            key, i = idx.group(1), int(idx.group(2))
            if isinstance(current, dict) and key in current and isinstance(current[key], list) and i < len(current[key]):
                current = current[key][i]
            else:
                return None
            continue
        if re.match(r"^\[(\d+)\]$", part):
            i = int(re.match(r"^\[(\d+)\]$", part).group(1))
            if isinstance(current, list) and i < len(current):
                current = current[i]
            else:
                return None
            continue
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def _check_quotes(payload: dict[str, Any], content: dict[str, Any], input_root: Path) -> list[str]:
    failures: list[str] = []
    checked = 0
    verified = 0
    candidates = content.get("检索结果", {}).get("candidates", [])
    for cand in candidates:
        for h in cand.get("criteria_hits", []):
            quote = h.get("quote")
            locator = h.get("locator")
            if not quote or not locator:
                continue
            checked += 1
            field = _field_by_locator(locator, input_root)
            if field is None:
                failures.append(f"{cand['doc_id']} {h['id']}: locator unresolvable {locator}")
                continue
            if norm_ws(quote) not in norm_ws(field):
                failures.append(f"{cand['doc_id']} {h['id']}: quote not in pointed field ({locator})")
            else:
                verified += 1
    rec = (content.get("证据记录") or {}).get("quote_verification") or {}
    if rec.get("checked") is not None and checked != rec.get("checked"):
        failures.append(f"quote_verification.checked mismatch: recorded {rec.get('checked')} vs rechecked {checked}")
    if rec.get("failed"):
        failures.append("recorded quote_verification.failed > 0")
    return failures


def _check_scores(content: dict[str, Any], ranking_rules: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    weights = (ranking_rules or {}).get("weights") or {"coverage": 0.45, "evidence": 0.25, "design": 0.15, "recency": 0.10, "metadata": 0.05}
    for cand in content.get("检索结果", {}).get("candidates", []):
        parts = cand.get("score_parts") or {}
        score = cand.get("score")
        if not parts or score is None:
            continue
        wsum = sum(weights.values()) or 1.0
        recomputed = 100.0 * sum(weights[k] * (parts.get(k) or 0.0) for k in weights) / wsum
        if abs(recomputed - score) > 0.01:
            failures.append(f"{cand['doc_id']}: score {score} != recomputed {round(recomputed, 2)}")
    return failures


def _check_tiers(payload: dict[str, Any], content: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    criteria = content.get("检索结果", {}).get("criteria", [])
    by_id = {c["id"]: c for c in criteria}
    no_criteria = len(criteria) == 0
    question = content.get("检索结果", {}).get("research_question", {}).get("text", "")
    question_type = "synthesis" if _wants_synthesis(question, criteria) else "original"
    conflicts = content.get("证据记录", {}).get("conflicts", [])
    unresolved_ids = {c["doc_id"] for c in conflicts if c.get("final_decision") == "pending"}
    from tier import assign_tier

    for cand in content.get("检索结果", {}).get("candidates", []):
        hits = []
        for h in cand.get("criteria_hits", []):
            c = by_id.get(h["id"], {})
            hits.append(
                {
                    "id": h["id"],
                    "facet": h.get("facet"),
                    "type": c.get("type"),
                    "hard": c.get("hard"),
                    "state": h.get("state"),
                    "polarity": h.get("polarity"),
                    "quote": h.get("quote"),
                    "locator": h.get("locator"),
                    "quote_verified": h.get("quote_verified"),
                    "strength": h.get("strength"),
                }
            )
        profile = cand.get("profile") or {}
        flags = cand.get("flags") or []
        title_traps = []
        for h in hits:
            if h.get("title_only") and h.get("facet") in ("population", "object", "study_type"):
                title_traps.append({"criterion": h["id"], "facet": h["facet"]})
        record_result = {
            "hits": hits,
            "title_traps": title_traps,
            "quote_stats": {"checked": 0, "verified": 0, "failed": 0},
            "missing_fields": [],
            "has_abstract": bool(hits),
            "title_only_count": sum(1 for h in hits if h.get("title_only")),
        }
        unresolved = cand["doc_id"] in unresolved_ids
        replay = assign_tier(record_result, criteria, profile, question_type, unresolved, no_criteria)
        if replay["tier"] != cand.get("tier") or replay["decision"] != cand.get("decision"):
            failures.append(f"{cand['doc_id']}: tier replay {replay['tier']}/{replay['decision']} != recorded {cand.get('tier')}/{cand.get('decision')}")
        if cand.get("tier") == "D_excluded":
            rule = cand.get("exclusion_rule") or ""
            if not rule:
                failures.append(f"{cand['doc_id']}: excluded without exclusion_rule")
    return failures


def _wants_synthesis(question: str, criteria: list[dict[str, Any]]) -> bool:
    q = (question or "").lower()
    if any(m in q for m in ("systematic review", "meta-analysis", "meta analysis", "evidence synthesis", "系统综述", "meta 分析", "证据综合", "荟萃")):
        return True
    for c in criteria:
        if c.get("facet") == "study_type" and any(p in c.get("text", "").lower() for p in ("systematic review", "meta-analysis", "meta分析", "综述")):
            return True
    return False


def _check_counts(payload: dict[str, Any], content: dict[str, Any], ranking_rules: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    counts = content.get("检索结果", {}).get("counts", {})
    candidates = content.get("检索结果", {}).get("candidates", [])
    keep = sum(1 for c in candidates if c.get("decision") == "keep")
    pending = sum(1 for c in candidates if c.get("decision") == "pending")
    exclude = sum(1 for c in candidates if c.get("decision") == "exclude")
    if counts.get("keep") != keep or counts.get("pending") != pending or counts.get("exclude") != exclude:
        failures.append("counts keep/pending/exclude mismatch")
    if keep + pending + exclude != counts.get("records_total"):
        failures.append("keep+pending+exclude != records_total")
    clusters = content.get("证据记录", {}).get("duplicate_clusters", [])
    # A linked secondary report shares its parent trial's study unit.
    expect = counts.get("records_total", 0)
    for c in clusters:
        rel, members = c.get("relation"), c.get("members") or []
        linked = any("linked_report" in b for b in (c.get("basis") or []))
        if rel in ("duplicate", "preprint_published", "variant"):
            expect -= max(len(members) - 1, 0)
        elif rel == "companion" and linked:
            expect -= max(len(members) - 1, 0)
    if counts.get("unique_studies") != expect:
        failures.append("unique_studies != study_units(duplicate_clusters)")
    seen_ids = [c["doc_id"] for c in candidates]
    if len(set(seen_ids)) != len(seen_ids):
        failures.append("candidate doc_ids not unique")
    # core_set contract: evidence-backed tiers only, length <= k, and
    # k_effective == len(core_set).  E_pending must not occupy a core slot.
    core = content.get("检索结果", {}).get("core_set", [])
    k = (ranking_rules or {}).get("k")
    k_eff = (ranking_rules or {}).get("k_effective")
    # len(core) may exceed k only through the documented boundary-tie extension.
    if k is not None and k_eff is not None and len(core) > k_eff:
        failures.append(f"core_set has {len(core)} > k_effective={k_eff}")
    if k_eff is not None and k_eff != len(core):
        failures.append(f"k_effective {k_eff} != len(core_set) {len(core)}")
    if (ranking_rules or {}).get("cut_splits_tie") and k is not None and not (k_eff or 0) > k:
        failures.append("cut_splits_tie true but k_effective not > k")
    pending_in_core = [c.get("doc_id") for c in core if c.get("tier") not in ("A_core", "B_method")]
    if pending_in_core:
        failures.append(f"core_set holds non-evidence tiers: {pending_in_core}")
    if core:
        ran = [c["rank"] for c in core]
        if ran != sorted(ran):
            failures.append("core_set ranks not sorted")
        if (ranking_rules or {}).get("cut_splits_tie") and not (ranking_rules or {}).get("k_effective", k) > k:
            failures.append("cut_splits_tie true but k_effective not > k")
    return failures


def recheck_files(result_path: Path, input_root: Path, is_self: bool = False) -> dict[str, Any]:
    payload = json.loads(result_path.read_text(encoding="utf-8-sig"))
    output_contract = payload.get("output_contract") or {}
    content = output_contract.get("检索结果") and {"检索结果": output_contract.get("检索结果"), "证据记录": output_contract.get("证据记录"), "状态说明": output_contract.get("状态说明")} or payload
    if "检索结果" not in content:
        content = payload
    failures: list[str] = []
    failures += _check_quotes(payload, content, input_root)
    content_retrieval = content.get("检索结果", {})
    failures += _check_scores(content, content_retrieval.get("ranking_rules") or {})
    failures += _check_tiers(payload, content)
    failures += _check_counts(payload, content, content_retrieval.get("ranking_rules") or {})
    result = "PASS" if not failures else "FAIL"
    return {"result": result, "failures": failures}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Independent recheck of result.json against its input.")
    p.add_argument("--result", type=Path, required=True)
    p.add_argument("--input", type=Path, default=Path("/input"))
    args = p.parse_args(argv)
    try:
        out = recheck_files(args.result, args.input)
    except Exception as exc:  # noqa: BLE001
        out = {"result": "FAIL", "failures": [f"{type(exc).__name__}: {exc}"]}
    print(json.dumps({"result": out["result"], "failures": out["failures"]}, ensure_ascii=False, indent=2))
    return 0 if out["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())