#!/usr/bin/env python3
"""Merge adjudication batches into a deterministic result.json and report."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CATEGORIES = ["fact", "citation_support", "method", "statistics", "argument", "norms"]
SECTIONS = ["abstract", "methods", "results", "discussion", "references"]
FIXED_KEYS = {
    "case_id", "status", "requirements", "findings", "evidence", "coverage",
    "changes", "limits", "output_contract",
}
KEY_SYNONYMS = [
    ("findings", {"findings", "review_report", "issues", "审查报告", "问题清单"}),
    ("evidence", {"evidence", "basis", "basis_and_limits", "evidence_and_limits",
                  "依据与边界", "依据和边界", "证据", "sources"}),
    ("status", {"status", "结果状态", "state"}),
    ("coverage", {"coverage", "覆盖", "覆盖范围"}),
    ("changes", {"changes", "change_records", "变更记录"}),
    ("requirements", {"requirements", "要求", "检查项"}),
    ("case_id", {"case_id", "caseid", "案例编号"}),
    ("limits", {"limits", "边界", "限制"}),
]


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def cell(value: Any) -> str:
    text = str(value if value is not None else "")
    return text.replace("|", "\\|").replace("\n", " ")


def contract_keys(case: Dict[str, Any]) -> List[str]:
    raw = case.get("output_contract")
    if isinstance(raw, dict):
        return [str(key) for key in raw.keys()]
    if isinstance(raw, list):
        keys = []
        for item in raw:
            if isinstance(item, str):
                keys.append(item)
            elif isinstance(item, dict):
                for key in ("key", "name", "field"):
                    if item.get(key):
                        keys.append(str(item[key]))
                        break
        return keys
    if isinstance(raw, str) and raw.strip():
        return [raw.strip()]
    return []


def map_contract_key(key: str) -> Optional[str]:
    low = key.strip().lower().replace("-", "_").replace(" ", "_")
    for target, names in KEY_SYNONYMS:
        if low in names:
            return target
    return low if low in FIXED_KEYS else None


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Finalize result.json and audit_report.md")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    args = parser.parse_args(argv)
    input_dir = Path(args.input)
    work = Path(args.work)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    case = load_json(input_dir / "case.json", {}) or {}
    inventory = load_json(work / "input_inventory.json", {}) or {}
    queue = load_json(work / "queue.json", {}) or {}
    requirements_in = (load_json(work / "requirements.json", {}) or {}).get("requirements", [])
    claims_doc = load_json(work / "claims.json", {}) or {}
    claims = claims_doc.get("claims", [])
    refs = (load_json(work / "refs.json", {}) or {}).get("references", [])
    case_id = str(case.get("case_id") or inventory.get("case_id") or "unknown-case")

    batches: List[Dict[str, Any]] = []
    for path in sorted((work / "findings").glob("batch_*.json")):
        data = load_json(path, None)
        if not isinstance(data, dict):
            continue
        batch_id = str(data.get("batch_id") or path.stem)
        findings = data.get("findings") if isinstance(data.get("findings"), list) else []
        clean = data.get("checked_clean") if isinstance(data.get("checked_clean"), list) else []
        for finding in findings:
            if isinstance(finding, dict):
                finding.setdefault("finding_id", "F-UNKNOWN")
        for item in clean:
            if isinstance(item, dict):
                item["batch_id"] = batch_id
        batches.append({
            "batch_id": batch_id, "findings": findings, "checked_clean": clean,
            "downgraded": data.get("downgraded") if isinstance(data.get("downgraded"), list) else [],
            "uncertainties": data.get("uncertainties") if isinstance(data.get("uncertainties"), list) else [],
        })
    batches.sort(key=lambda item: item["batch_id"])

    findings: List[Dict[str, Any]] = []
    clean: List[Dict[str, Any]] = []
    changes: List[Dict[str, Any]] = []
    batch_uncertainties: List[Dict[str, Any]] = []
    for batch in batches:
        findings.extend(batch["findings"])
        clean.extend(batch["checked_clean"])
        batch_uncertainties.extend(batch["uncertainties"])
        changes.append({
            "batch": batch["batch_id"],
            "adjudicated": len(batch["findings"]) + len(batch["checked_clean"]),
            "findings": len(batch["findings"]),
            "clean": len(batch["checked_clean"]),
            "downgraded": batch["downgraded"],
        })
    findings.sort(key=lambda item: (str(item.get("claim_locator") or ""), str(item.get("finding_id") or "")))
    clean.sort(key=lambda item: (str(item.get("claim_locator") or ""), str(item.get("claim_id") or "")))

    # Match adjudications to queue items.  A claim can appear under more than
    # one category, so category-specific matching is preferred.
    queue_items = queue.get("items", []) if isinstance(queue.get("items"), list) else []
    item_by_id = {str(item.get("item_id")): item for item in queue_items}
    matched: set[str] = set()
    category_adjudicated: Dict[str, int] = {key: 0 for key in CATEGORIES}
    section_findings: set[str] = set()
    section_checked: set[str] = set()
    claim_sections = {str(c.get("claim_id")): str(c.get("section") or "") for c in claims}

    def match_item(locator: str, category: Optional[str], claim_id: str) -> Optional[Dict[str, Any]]:
        if claim_id in item_by_id:
            candidate = item_by_id[claim_id]
            matched.add(str(candidate.get("item_id")))
            return candidate
        candidates = [item for item in queue_items
                      if str(item.get("locator") or "") == locator
                      and (not category or item.get("category") == category)]
        if not candidates:
            candidates = [item for item in queue_items if str(item.get("locator") or "") == locator]
        if candidates:
            matched.add(str(candidates[0].get("item_id")))
            return candidates[0]
        return None

    for finding in findings:
        item = match_item(str(finding.get("claim_locator") or ""), str(finding.get("category") or ""),
                          str(finding.get("claim_id") or ""))
        category = str((item or {}).get("category") or finding.get("category") or "")
        if category in category_adjudicated:
            category_adjudicated[category] += 1
        locator = str((item or {}).get("locator") or finding.get("claim_locator") or "")
        section = str((item or {}).get("section") or "")
        if not section:
            section = claim_sections.get(str(finding.get("claim_id") or ""), "")
        if section in SECTIONS:
            section_findings.add(section)
    for item in clean:
        queue_item = match_item(str(item.get("claim_locator") or ""), None, str(item.get("claim_id") or ""))
        category = str((queue_item or {}).get("category") or "")
        if category in category_adjudicated:
            category_adjudicated[category] += 1
        section = str((queue_item or {}).get("section") or "")
        if not section:
            section = claim_sections.get(str(item.get("claim_id") or ""), "")
        if section in SECTIONS:
            section_findings.add(section)

    tier1 = [item for item in queue_items if item.get("tier") == 1]
    unmatched_tier1 = [item for item in tier1 if str(item.get("item_id")) not in matched]
    not_checked = [{"item": str(item.get("item_id")),
                    "locator": str(item.get("locator") or ""),
                    "reason": "budget"} for item in unmatched_tier1]

    categories: Dict[str, str] = {}
    for category in CATEGORIES:
        has_finding = any(str(item.get("category") or "") == category for item in findings)
        has_clean = False
        for item in clean:
            queue_item = match_item(str(item.get("claim_locator") or ""), None, str(item.get("claim_id") or ""))
            if queue_item and queue_item.get("category") == category:
                has_clean = True
                break
        tier1_category = any(item.get("category") == category for item in tier1)
        if has_finding:
            categories[category] = "findings"
        elif has_clean:
            categories[category] = "checked"
        elif tier1_category:
            categories[category] = "not_checked"
        else:
            categories[category] = "not_applicable"

    sections: Dict[str, str] = {}
    for section in SECTIONS:
        tier1_section = any(item.get("section") == section for item in tier1)
        if section in section_findings:
            sections[section] = "findings"
        elif section in section_checked:
            sections[section] = "checked"
        elif section == "references" and refs:
            sections[section] = "checked"
        elif tier1_section:
            sections[section] = "not_checked"
        else:
            sections[section] = "not_applicable"

    evidence_sources: List[Dict[str, Any]] = []
    seen_sources: set[Tuple[str, str, str]] = set()
    for finding in findings:
        source = finding.get("source")
        if not isinstance(source, dict):
            continue
        key = (str(source.get("work") or ""), str(source.get("doi_or_id") or ""),
               str(source.get("access") or ""))
        if key in seen_sources:
            continue
        seen_sources.add(key)
        evidence_sources.append({
            "work": source.get("work"), "doi_or_id": source.get("doi_or_id"),
            "access": source.get("access"), "version_status": source.get("version_status"),
            "locator": source.get("locator"), "snapshot": source.get("snapshot"),
        })
    evidence_sources.sort(key=lambda item: (str(item.get("work") or ""), str(item.get("doi_or_id") or "")))

    uncertainties: List[Dict[str, Any]] = []
    seen_uncertainty: set[str] = set()
    for finding in findings:
        if finding.get("verdict") == "undetermined":
            item = {
                "item": str(finding.get("finding_id") or ""),
                "why": str(finding.get("support_gap") or "source not available in input"),
                "what_would_resolve": "Obtain the cited source text and re-run the citation-support check.",
            }
            if item["why"] not in seen_uncertainty:
                seen_uncertainty.add(item["why"])
                uncertainties.append(item)
    for item in batch_uncertainties:
        if isinstance(item, dict) and str(item.get("why") or "") not in seen_uncertainty:
            uncertainties.append(item)
            seen_uncertainty.add(str(item.get("why") or ""))

    # Requirements: map by category to findings or checked-clean records.
    requirements: List[Dict[str, Any]] = []
    for req in requirements_in:
        category = str(req.get("category") or "")
        addressed = [str(f.get("finding_id")) for f in findings if str(f.get("category") or "") == category]
        clean_for_category = []
        for item in clean:
            queue_item = match_item(str(item.get("claim_locator") or ""), None, str(item.get("claim_id") or ""))
            if queue_item and queue_item.get("category") == category:
                clean_for_category.append("checked_clean:" + str(item.get("claim_id") or ""))
        if addressed:
            state, reason = "answered", "Addressed by finding(s) in category %s." % category
        elif clean_for_category:
            addressed = clean_for_category
            state, reason = "answered", "Category %s was checked and reported clean." % category
        elif categories.get(category) == "not_applicable":
            state, reason = "not_applicable", "No input text mapped to category %s." % category
        else:
            state, reason = "not_checked", "Category %s was not adjudicated within budget." % category
        requirements.append({
            "id": req.get("id"), "text": req.get("text"),
            "addressed_by": addressed, "state": state, "reason": reason,
        })

    contract = case.get("output_contract")
    required_keys = contract_keys(case)
    passthrough: Dict[str, Any] = {}
    unknown_keys: List[str] = []
    for key in required_keys:
        target = map_contract_key(key)
        if target is None:
            passthrough[key] = None
            unknown_keys.append(key)
        elif target == "evidence":
            passthrough[key] = {"sources": evidence_sources, "checked_clean": clean,
                                "uncertainties": uncertainties}
        elif target == "findings":
            passthrough[key] = findings
        elif target == "requirements":
            passthrough[key] = requirements
        elif target == "status":
            passthrough[key] = None  # filled after status is decided
        elif target == "coverage":
            passthrough[key] = None  # filled after coverage is built
        elif target == "changes":
            passthrough[key] = changes
        elif target == "limits":
            passthrough[key] = None
        elif target == "case_id":
            passthrough[key] = case_id
        else:
            passthrough[key] = None

    material_chars = sum(int(m.get("chars") or 0) for m in inventory.get("materials", []))
    no_text = material_chars == 0 or (not claims and not claims_doc.get("headings"))
    any_undetermined = any(f.get("verdict") == "undetermined" for f in findings)
    missing_contract = bool(unknown_keys)
    if no_text:
        status = "failed"
    elif unmatched_tier1 or any(value == "not_checked" for value in categories.values()) or any_undetermined or missing_contract:
        status = "partial"
    else:
        status = "success"

    limits: List[str] = [
        "Source identity was not verified online; DOI, arXiv and venue strings reflect the input text only.",
    ]
    if no_text:
        limits.append("No readable manuscript text was extracted; the audit could not be performed.")
    if unmatched_tier1:
        limits.append("%d first-tier queue item(s) were not adjudicated (budget)." % len(unmatched_tier1))
    not_in_input = sum(1 for f in findings
                       if str((f.get("source") or {}).get("access") or "") == "not_in_input")
    if not_in_input:
        limits.append("%d finding(s) cite a source that is not present in the input; those verdicts remain undetermined." % not_in_input)
    if inventory.get("degraded"):
        limits.append("Preparation degradation: " + "; ".join(str(x) for x in inventory["degraded"]) + ".")
    if unknown_keys:
        limits.append("Unknown output_contract key(s) set to null: " + ", ".join(unknown_keys) + ".")
    if not required_keys:
        limits.append("case.json did not name output_contract keys; fixed result keys were emitted.")
    if status == "partial" and any_undetermined:
        limits.append("At least one finding is undetermined; status is partial rather than success.")

    coverage = {
        "categories": categories,
        "sections": sections,
        "queue_total": len(tier1),
        "adjudicated": len(findings) + len(clean),
        "not_checked": not_checked,
        "queue_tiers": {
            "tier1": len(tier1),
            "tier2": int(queue.get("tier2_count") or 0),
            "tier3": int(queue.get("tier3_count") or 0),
        },
    }
    for key in required_keys:
        target = map_contract_key(key)
        if target == "status":
            passthrough[key] = status
        elif target == "coverage":
            passthrough[key] = coverage
        elif target == "limits":
            passthrough[key] = limits

    result: Dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "requirements": requirements,
        "findings": findings,
        "evidence": {
            "sources": evidence_sources,
            "checked_clean": clean,
            "uncertainties": uncertainties,
        },
        "coverage": coverage,
        "changes": changes,
        "limits": limits,
        "output_contract": contract if isinstance(contract, dict) else (
            {"keys": required_keys} if required_keys else {}),
    }
    for key, value in passthrough.items():
        if key not in FIXED_KEYS:
            result[key] = value
    # Contract keys that collide with fixed keys need no duplicate; the fixed
    # key already carries the required content.
    result_path = output / "result.json"
    tmp_path = output / ".result.json.tmp"
    tmp_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(result_path)

    lines = [
        "# Audit report",
        "",
        "Case: `%s`  " % case_id,
        "Status: `%s`  " % status,
        "Findings: %d  " % len(findings),
        "Checked clean: %d" % len(clean),
        "",
        "## Findings",
        "",
        "| ID | Locator | Quote | Verdict | Severity | Revision | Rule |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for finding in findings:
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            cell(finding.get("finding_id")), cell(finding.get("claim_locator")),
            cell(finding.get("claim_quote")), cell(finding.get("verdict")),
            cell(finding.get("severity")), cell(finding.get("revision")),
            cell(finding.get("rule_id")),
        ))
    lines.extend([
        "",
        "## Coverage",
        "",
        "| Dimension | State |",
        "| --- | --- |",
    ])
    for category in CATEGORIES:
        lines.append("| category:%s | %s |" % (category, categories[category]))
    for section in SECTIONS:
        lines.append("| section:%s | %s |" % (section, sections[section]))
    lines.extend(["", "## Limits", ""])
    for limit in limits:
        lines.append("- " + limit)
    report = "\n".join(lines) + "\n"
    report_path = output / "audit_report.md"
    tmp_report = output / ".audit_report.md.tmp"
    tmp_report.write_text(report, encoding="utf-8")
    tmp_report.replace(report_path)
    print("finalized case_id=%s status=%s findings=%d clean=%d output=%s"
          % (case_id, status, len(findings), len(clean), result_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
