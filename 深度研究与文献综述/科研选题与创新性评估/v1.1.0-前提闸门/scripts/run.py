#!/usr/bin/env python3
"""One-command premise audit.

prepare -> extract_premises -> verify -> matrix -> finalize

Writes result.json with every output_contract key, plus premise_ledger.csv and
audit_report.md. Standard library only; no network.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import traceback
from collections import OrderedDict

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gate            # noqa: E402
import matrix          # noqa: E402
import premise as premise_mod   # noqa: E402
from common import (content_tokens, contract_keys, find_key, index_pages,  # noqa: E402
                    load_material, material_paths, normalise, passage_windows,
                    read_case, read_task)

FALLBACK_CONTRACT = ("case_id", "premise_ledger", "constraint_matrix",
                     "feasibility_verdict", "evidence_matrix", "findings",
                     "uncertainty", "run_status")
MAX_BYTES = 4 * 1024 * 1024       # keep huge PDFs out of the candidate pool


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="topic premise audit")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    return parser.parse_args(argv)


# ------------------------------------------------------------------ prepare ---

def load_sources(input_dir, envelope, tool_calls):
    sources = OrderedDict()
    pages_by_source = {}
    passages = []
    for idx, path in enumerate(material_paths(input_dir, envelope), start=1):
        rel = os.path.relpath(path, input_dir).replace(os.sep, "/")
        source_id = os.path.basename(path)
        if os.path.getsize(path) > MAX_BYTES:
            tool_calls.append({"tool": "load", "target": rel, "status": "skipped",
                               "error": "file exceeds %d bytes" % MAX_BYTES})
            sources[source_id] = {"source_id": source_id, "path": rel, "readable": False,
                                  "method": None, "pages": 0, "chars": 0,
                                  "attempts": [], "reason": "file too large"}
            pages_by_source[source_id] = {}
            continue
        text, readable, method, attempts = load_material(path)
        for attempt in attempts:
            tool_calls.append({"tool": attempt["tool"], "target": rel,
                               "status": attempt["status"], "error": attempt["error"]})
        pages = index_pages(text) if readable else []
        pages_by_source[source_id] = {p["page"]: p for p in pages}
        sources[source_id] = {
            "source_id": source_id, "path": rel, "readable": bool(readable),
            "method": method, "pages": len(pages), "chars": len(text),
            "attempts": attempts,
            "reason": None if readable else "no extractable text",
        }
        if readable:
            for passage in passage_windows(pages):
                passages.append({
                    "source_id": source_id,
                    "text": passage["text"],
                    "page": passage["page"],
                    "line": passage["line"],
                    "tokens": sorted(content_tokens(passage["text"])),
                })
    return sources, pages_by_source, passages


# ---------------------------------------------------------------- finalize ----

def build_evidence_matrix(sources, rows):
    """The evidence table: one row per premise, with what backs it or why not."""
    matrix_rows = []
    for row in rows:
        matrix_rows.append({
            "premise_id": row["premise_id"],
            "verdict": row["verdict"],
            "source": row.get("source"),
            "page": row.get("page"),
            "line": row.get("line"),
            "quote": row.get("quote"),
            "relevance": row.get("relevance", 0.0),
            "reason": row.get("note"),
        })
    return matrix_rows


def build_findings(rows, kind_matrix):
    findings = []
    for row in rows:
        if row["verdict"] == "supported":
            continue
        severity = "blocking" if row["verdict"] in (
            "refuted", "quote_not_verbatim", "locator_mismatch") else "major"
        if row["verdict"] == "assumption_unverified":
            severity = "open"
        findings.append({
            "severity": severity,
            "area": "premise",
            "premise_id": row["premise_id"],
            "detail": "%s - %s" % (row["verdict"], row.get("note") or ""),
        })
    for gap in matrix.gaps(kind_matrix):
        findings.append({"severity": "blocker" if gap["status"] == "not_granted" else "major",
                         "area": "constraint",
                         "premise_id": gap["kind"],
                         "detail": "%s - %s" % (gap["status"], gap["detail"])})
    order = {"blocker": 0, "blocking": 1, "major": 2, "open": 3}
    findings.sort(key=lambda f: (order.get(f["severity"], 9), str(f["premise_id"])))
    return findings


def build_uncertainty(rows, sources, kind_matrix):
    unreadable = [s["source_id"] for s in sources.values() if not s["readable"]]
    open_ids = [r["premise_id"] for r in rows if r["verdict"] == "assumption_unverified"]
    rejected = [{"premise_id": r["premise_id"], "why": r["verdict"]}
                for r in rows if r["verdict"] in
                ("quote_not_verbatim", "locator_mismatch", "source_missing")]
    conflicts = [{"premise_id": r["premise_id"], "quote": r.get("quote"),
                  "source": r.get("source")} for r in rows if r["verdict"] == "refuted"]
    return {
        "open_assumptions": open_ids,
        "rejected_evidence": rejected,
        "conflicting_evidence": conflicts,
        "unreadable_sources": unreadable,
        "constraint_gaps": [g["kind"] for g in matrix.gaps(kind_matrix)],
        "undetermined_items": sorted(set(open_ids) | {r["premise_id"] for r in rejected}),
        "note": "silence in the material is reported as an assumption, never as support",
    }


def quality_metrics(rows, sources, passages, kind_matrix):
    total = len(rows)
    supported = sum(1 for r in rows if r["verdict"] == "supported")
    verbatim = sum(1 for r in rows
                   if r["verdict"] == "supported" or r.get("quote_path_ok"))
    with_locator = sum(1 for r in rows
                       if r["verdict"] == "supported" and r.get("line"))
    return {
        "premises_total": total,
        "premises_supported": supported,
        "assumptions_open": sum(1 for r in rows
                                if r["verdict"] == "assumption_unverified"),
        "evidence_accept_rate": round(supported / total, 4) if total else 0.0,
        "quote_veracity": 1.0 if supported == 0 else round(verbatim / float(supported), 4),
        "locator_veracity": 1.0 if supported == 0 else round(with_locator / float(supported), 4),
        "constraints_granted": sum(1 for r in kind_matrix if r["status"] == "granted"),
        "constraints_total": len(kind_matrix),
        "passages_indexed": len(passages),
        "sources_readable": sum(1 for s in sources.values() if s["readable"]),
        "sources_total": len(sources),
    }


def run_status_of(sources, rows, passages, failed_reason=None):
    if failed_reason:
        return {"status": "failed", "reason": failed_reason,
                "status_breakdown": {"failed": 1}}
    readable = [s for s in sources.values() if s["readable"]]
    if not sources:
        return {"status": "partial", "reason": "no material supplied",
                "status_breakdown": {"partial": 1, "failed": 0, "success": 0}}
    if not readable:
        return {"status": "partial", "reason": "no source could be read",
                "status_breakdown": {"partial": 1, "failed": len(sources), "success": 0}}
    if not rows:
        return {"status": "partial", "reason": "the proposal states no checkable premise",
                "status_breakdown": {"partial": 1, "failed": 0, "success": 0}}
    if len(readable) < len(sources):
        return {"status": "partial",
                "reason": "some sources were unreadable",
                "status_breakdown": {"partial": 1,
                                     "failed": len(sources) - len(readable),
                                     "success": len(readable)}}
    return {"status": "success", "reason": None,
            "status_breakdown": {"partial": 0, "failed": 0, "success": len(readable)}}


def write_ledger_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["premise_id", "verdict", "source", "page", "line",
                         "relevance", "reason"])
        for row in rows:
            writer.writerow([row["premise_id"], row["verdict"], row.get("source") or "",
                             row.get("page") or "", row.get("line") or "",
                             row.get("relevance", 0.0), row.get("note") or ""])


def write_report(path, case_id, verdict, rows, kind_matrix, sources, status):
    lines = ["# Premise audit - %s" % case_id, "",
             "Verdict: **%s**" % verdict["verdict"], ""]
    if verdict["blocked_by"]:
        lines.append("Blocked by: %s" % ", ".join(verdict["blocked_by"]))
    if verdict["remaining_assumptions"]:
        lines.append("Remaining assumptions: %s"
                     % ", ".join(verdict["remaining_assumptions"]))
    lines += ["", "## Premises", "",
              "| premise | verdict | source | page:line |",
              "| --- | --- | --- | --- |"]
    for row in rows:
        loc = ("%s:%s" % (row.get("page"), row.get("line"))
               if row.get("page") else "-")
        lines.append("| %s | %s | %s | %s |"
                     % (row["premise_id"], row["verdict"],
                        row.get("source") or "-", loc))
    lines += ["", "## Constraints", "", "| kind | status | detail |",
              "| --- | --- | --- |"]
    for row in kind_matrix:
        detail = matrix._detail(row)      # same wording as the JSON
        lines.append("| %s | %s | %s |" % (row["label"], row["status"], detail))
    lines += ["", "## Sources", "", "| source | readable | method | pages |",
              "| --- | --- | --- | --- |"]
    for entry in sources.values():
        lines.append("| %s | %s | %s | %d |"
                     % (entry["source_id"], entry["readable"],
                        entry["method"] or "-", entry["pages"]))
    lines += ["", "Run status: %s%s"
              % (status["status"],
                 (" - " + status["reason"]) if status.get("reason") else "")]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main(argv=None):
    args = parse_args(argv)
    os.makedirs(args.work, exist_ok=True)
    os.makedirs(args.output, exist_ok=True)

    tool_calls = []
    failed_reason = None
    envelope, task_text = {}, ""
    sources, pages_by_source, passages = OrderedDict(), {}, []
    rows, kind_matrix, verdict = [], [], {}
    status = {}

    try:
        envelope = read_case(args.input)
        task_text = read_task(args.input)
        sources, pages_by_source, passages = load_sources(args.input, envelope, tool_calls)

        premises = premise_mod.extract(envelope) if (envelope or sources) else []
        premise_mod.dump_premises(args.work, premises)

        alias = {}
        page_texts = {sid: "\n".join(p["text"] for p in pages.values())
                      for sid, pages in pages_by_source.items()}
        for premise in premises:
            candidates = gate.rank_candidates(premise, passages)
            rows.append(gate.verify_one(premise, candidates, sources,
                                        pages_by_source, page_texts))

        apply_receipts(rows)
        kind_matrix = matrix.build(premises, rows, sources)
        verdict = gate.verdict_from(rows)
        status = run_status_of(sources, rows, passages)
    except Exception as exc:                                   # noqa: BLE001
        failed_reason = "%s: %s" % (type(exc).__name__, exc)
        status = run_status_of(sources, rows, passages, failed_reason)
        with open(os.path.join(args.output, "audit_report.md"), "a",
                  encoding="utf-8") as fh:
            fh.write("\n```\n%s\n```\n" % traceback.format_exc())

    case_id = envelope.get("case_id") or find_key(envelope, "case_id") or "unknown"
    contract = contract_keys(envelope, FALLBACK_CONTRACT)

    evidence = build_evidence_matrix(sources, rows)
    findings = build_findings(rows, kind_matrix)
    uncertainty = build_uncertainty(rows, sources, kind_matrix)
    metrics = quality_metrics(rows, sources, passages, kind_matrix)

    core = OrderedDict([
        ("case_id", case_id),
        ("research_question", find_key(envelope, "research_question") or ""),
        ("premise_ledger", rows),
        ("constraint_matrix", kind_matrix),
        ("feasibility_verdict", verdict),
        ("evidence_matrix", evidence),
        ("quality_metrics", metrics),
        ("findings", findings),
        ("uncertainty", uncertainty),
        ("sources", list(sources.values())),
        ("run_status", status),
    ])
    result = OrderedDict()
    result["case_id"] = case_id
    for key in contract:
        result[key] = core.get(key, None)
    for key, value in core.items():
        if key not in result:
            result[key] = value
    result["contract_map"] = {k: {"present": k in result,
                                  "status": "reported" if result.get(k) is not None
                                  else "absent"}
                              for k in contract}
    result["reproducibility"] = {
        "command": "python3 scripts/run.py --input %s" % args.input,
        "deterministic": True,
        "model_calls": 0,
        "network": False,
        "task_present": bool(task_text),
    }

    out_path = os.path.join(args.output, "result.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2, sort_keys=False)
        fh.write("\n")
    write_ledger_csv(os.path.join(args.output, "premise_ledger.csv"), rows)
    write_report(os.path.join(args.output, "audit_report.md"), case_id,
                 verdict or {"verdict": "undetermined", "blocked_by": [],
                             "remaining_assumptions": []},
                 rows, kind_matrix, sources, status)

    print("DONE: %s  verdict=%s  premises=%d  supported=%d"
          % (out_path, (verdict or {}).get("verdict", "undetermined"),
             len(rows), metrics["premises_supported"]))
    return 0 if status.get("status") != "failed" else 1


def apply_receipts(rows):
    """Nothing to repair here; the gate is fail-closed by design."""
    for row in rows:
        if row["verdict"] == "supported" and not row.get("line"):
            row["verdict"] = "locator_mismatch"
            row["note"] = "no resolvable line for the accepted quote"


if __name__ == "__main__":
    sys.exit(main())
