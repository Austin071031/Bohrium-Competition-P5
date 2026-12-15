#!/usr/bin/env python3
"""One-command SLR integrity audit.

load -> index -> audit_claims -> audit_screening -> audit_prisma
     -> audit_criteria -> finalize
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import audit  # noqa: E402
from common import (contract_keys, find_key, load_material, read_case,  # noqa: E402
                    read_task, source_alias_map)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="SLR integrity audit")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    return parser.parse_args(argv)


def declared_included(envelope):
    draft = find_key(envelope, "draft")
    candidates = []
    if isinstance(draft, dict):
        for key in ("included", "included_ids", "included_studies", "inclusion"):
            value = draft.get(key)
            if isinstance(value, list):
                candidates = value
                break
    if not candidates:
        value = find_key(envelope, "screening")
        if isinstance(value, dict):
            for key in ("included", "included_ids", "inclusion"):
                if isinstance(value.get(key), list):
                    candidates = value[key]
                    break
    out = []
    for item in candidates:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict):
            rid = item.get("id") or item.get("study") or item.get("source")
            if rid:
                out.append(str(rid))
    return out


def band(scorecard):
    """Overall integrity band from the collected rates; None counts as not met."""
    def at_least(value, floor):
        return isinstance(value, (int, float)) and value >= floor

    if not at_least(scorecard.get("support_rate"), 0.0):
        return "unauditable"
    if (at_least(scorecard.get("support_rate"), 0.9)
            and at_least(scorecard.get("quote_veracity"), 0.95)
            and at_least(scorecard.get("locator_veracity"), 0.95)
            and at_least(scorecard.get("consistency_rate"), 0.9)
            and scorecard.get("prisma_arithmetic_ok")
            and scorecard.get("criteria_decidable")):
        return "defensible"
    if at_least(scorecard.get("quote_veracity"), 0.8):
        return "needs_repair"
    return "not_defensible"


def finalize(envelope, sources, claim_rows, screening_rows, criteria, prisma_counts,
             declared_ids, task_text):
    claim_audit_rows = audit.audit_claims(sources, claim_rows, source_alias_map(envelope))
    rates = audit.claim_rates(claim_audit_rows)
    screening = audit.screening_audit(screening_rows,
                                      declared_ids)
    prisma = audit.prisma_audit(prisma_counts, screening["recomputed_included"])
    criteria_result = audit.criteria_audit(criteria, screening_rows)

    scorecard = {
        "claims": rates["claims"],
        "supported_claims": rates["supported"],
        "support_rate": rates["support_rate"],
        "quote_veracity": rates["quote_veracity"],
        "locator_veracity": rates["locator_veracity"],
        "consistency_rate": screening["consistency_rate"],
        "prisma_arithmetic_ok": prisma["arithmetic_ok"],
        "criteria_decidable": criteria_result["criteria_decidable"],
    }
    scorecard["overall"] = band(scorecard)

    findings = []
    for row in claim_audit_rows:
        if row["verdict"] == "supported":
            continue
        severity = "blocking" if row["verdict"] in (
            "quote_not_verbatim", "source_missing", "unsupported_no_quote") else "major"
        findings.append({"severity": severity, "area": "claims",
                         "detail": "%s: %s - %s" % (row["claim_id"], row["verdict"], row["note"])})
    for issue in screening["issues"] + criteria_result["issues"]:
        findings.append({"severity": issue["severity"], "area": "screening/criteria",
                         "detail": "%s - %s" % (issue["issue"], issue["detail"])})
    for check in prisma["checks"]:
        if not check["pass"]:
            findings.append({"severity": "major", "area": "prisma",
                             "detail": "%s failed (%s)" % (check["check"], check["detail"])})
    order = {"blocking": 0, "major": 1, "minor": 2}
    findings.sort(key=lambda f: order.get(f["severity"], 3))

    scope = "material_only" if not claim_rows else ("full_draft" if declared_ids else "claims_only")

    material_missing = [name for name, e in sources.items() if not e["quotable"]]
    undecidable = [r["claim_id"] for r in claim_audit_rows
                   if r["verdict"] in ("source_not_quotable", "unsupported_no_quote")]
    breakdown = {"missing_material": material_missing,
                 "undecidable_items": undecidable, "run_failures": []}
    status = "success"
    if not sources:
        status = "partial"
    if not claim_rows:
        status = "partial"
    if material_missing or undecidable:
        status = "partial" if status == "success" else status

    payload = {
        "case_id": find_key(envelope, "case_id"),
        "research_question": find_key(envelope, "research_question") or _question_from_task(task_text),
        "audit_scope": scope,
        "claim_audit": claim_audit_rows,
        "claim_metrics": rates,
        "screening_audit": screening,
        "prisma_audit": prisma,
        "criteria_audit": criteria_result,
        "integrity_scorecard": scorecard,
        "findings": findings,
        "uncertainty": {
            "undecidable": undecidable,
            "notes": _uncertainty_notes(claim_audit_rows, material_missing),
        },
        "run_status": {"status": status, "status_breakdown": breakdown},
        "sources": [{"source_id": name, "kind": e["kind"], "quotable": e["quotable"],
                     "method": e["method"], "pages": len(e["pages"])}
                    for name, e in sources.items()],
    }
    return payload


def _question_from_task(text):
    for line in (text or "").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return stripped[:300]
    return None


def _uncertainty_notes(rows, material_missing):
    notes = []
    mismatched = [r for r in rows if r["verdict"] == "locator_mismatch"]
    if mismatched:
        notes.append("%d claim(s) quote real text but cite the wrong page; "
                     "locator_recovered names the page that actually holds the quote."
                     % len(mismatched))
    if material_missing:
        notes.append("These sources have no extractable text and could not be audited: %s"
                     % ", ".join(material_missing))
    notes.append("The audit verifies the draft against the material; it does not "
                 "judge whether the study design was appropriate for the question.")
    return notes


def apply_contract(payload, envelope):
    """Prefill every contract key; never blank one that already holds a value."""
    payload["contract_map"] = {}
    for key in contract_keys(envelope):
        if key in payload:
            payload["contract_map"][key] = "mapped"
        else:
            payload[key] = {"draft": True, "status": "unavailable",
                            "reason": "the case asks for this key but the audit does not produce it"}
            payload["contract_map"][key] = "unavailable"
    return payload


def write_outputs(payload, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    with open(os.path.join(output_dir, "result.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    columns = ("claim_id", "verdict", "source", "recorded_page", "locator_recovered",
               "note", "claim", "quote")
    with open(os.path.join(output_dir, "audit_ledger.csv"), "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in payload["claim_audit"]:
            writer.writerow(row)
    with open(os.path.join(output_dir, "audit_report.md"), "w", encoding="utf-8") as fh:
        fh.write(render_report(payload))


def render_report(payload):
    card = payload["integrity_scorecard"]
    lines = ["# SLR integrity audit", "",
             "- case: `%s`" % payload.get("case_id"),
             "- scope: `%s`" % payload["audit_scope"],
             "- run status: `%s`" % payload["run_status"]["status"],
             "- overall: **%s**" % card["overall"], "",
             "| metric | value |", "| --- | --- |"]
    for key in ("claims", "supported_claims", "support_rate", "quote_veracity",
                "locator_veracity", "consistency_rate", "prisma_arithmetic_ok",
                "criteria_decidable"):
        lines.append("| %s | %s |" % (key, card.get(key)))
    lines += ["", "## Findings", ""]
    if payload["findings"]:
        for item in payload["findings"]:
            lines.append("- **%s** (%s): %s" % (item["severity"], item["area"], item["detail"]))
    else:
        lines.append("- none: every audited claim and count held.")
    lines += ["", "## Uncertainty", ""]
    for note in payload["uncertainty"]["notes"]:
        lines.append("- " + note)
    return "\n".join(lines) + "\n"


def main(argv=None):
    args = parse_args(argv)
    os.makedirs(args.work, exist_ok=True)
    try:
        envelope = read_case(args.input)
        task_text = read_task(args.input)
        if not envelope:
            sys.exit("no case.json under %s" % args.input)
        sources = load_material(args.input)
        claims = audit.extract_claims(find_key(envelope, "claims"), find_key(envelope, "draft"))
        records = audit.screening_records(find_key(envelope, "screening"))
        criteria = find_key(envelope, "criteria")
        prisma = find_key(envelope, "prisma")
        declared = declared_included(envelope)

        payload = finalize(envelope, sources, claims, records, criteria, prisma,
                           declared, task_text)
        payload = apply_contract(payload, envelope)
        write_outputs(payload, args.output)
        print("DONE: %s  status=%s  overall=%s  claims=%d"
              % (os.path.join(args.output, "result.json"),
                 payload["run_status"]["status"], payload["integrity_scorecard"]["overall"],
                 len(payload["claim_audit"])))
        return 0
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001 - an audit must fail loudly, never silently
        traceback.print_exc()
        os.makedirs(args.output, exist_ok=True)
        failed = {"case_id": None, "run_status": {"status": "failed",
                  "status_breakdown": {"run_failures": [traceback.format_exc()]}}}
        with open(os.path.join(args.output, "result.json"), "w", encoding="utf-8") as fh:
            json.dump(failed, fh, ensure_ascii=False, indent=2)
        return 1


if __name__ == "__main__":
    sys.exit(main())
