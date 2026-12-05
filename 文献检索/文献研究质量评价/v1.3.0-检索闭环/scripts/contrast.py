#!/usr/bin/env python3
"""Local reproducible contrast between the full v1.3.0 strategy and a naive
"generic summary" baseline (docs/GAIN.md table).

Runs both strategies on the SAME input (an example case), writes a diff table to
work/contrast.json, and prints the GAIN.md markdown block. Local-only: the table
is honest ("本地自建对照…"), never claims to be the platform's official blank
baseline (白板), and is not part of result.json.

Usage:
    python3 scripts/contrast.py --case <case-dir> --work <work-dir>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import appraise  # noqa: E402
import generic  # noqa: E402
import retrieve  # noqa: E402
from extract import load_document  # noqa: E402


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def run_full(case_dir: Path) -> tuple[dict, dict]:
    """The full strategy: retrieval layer + scale + quote checks + bounds."""
    case = _load_json(case_dir / "case.json")
    task_text = (case_dir / "task.md").read_text(encoding="utf-8") if (case_dir / "task.md").is_file() else ""
    retrieval, notes, docs_to_build = retrieve.build_retrieval(case, case_dir / "case.json", case_dir, task_text)
    docs = []
    for spec in docs_to_build:
        if spec.get("path"):
            docs.append(load_document(Path(spec["path"]), doc_id=spec["doc_id"]))
        elif spec.get("text"):
            docs.append(load_document(case_dir / spec.get("locator", "placeholder"), doc_id=spec["doc_id"]))
    appraisals = []
    for doc in docs:
        appraisal = appraise.grade_document(doc)
        appraisal["doc_id"] = doc.doc_id
        appraisals.append(appraisal)
    return {"retrieval": retrieval, "appraisals": appraisals}, notes


def full_report(retrieval: dict, appraisals: list[dict]) -> dict:
    rows = [r for a in appraisals for r in a.get("rows", [])]
    decisive = [r for r in rows if r.get("grade") not in ("证据不足", "不可评价")]
    queues = sum(a.get("human_review_item_count", 0) for a in appraisals)
    calc = len([r for r in rows if r.get("calc")])
    labeled = len([r for r in rows if r.get("rule_id") and r.get("threshold")])
    return {
        "strategy": "full",
        "documents": len(appraisals),
        "appraisals": appraisals,
        "rows_total": len(rows),
        "rows_with_verified_quote": len([r for r in rows if r.get("quote")]),
        "decisive_ratio": round(len(decisive) / len(rows), 3) if rows else None,
        "type_checkpoints_covered": len(
            [r for r in rows if r.get("type_scope") and r.get("type_scope") != "fixed"]
        ),
        "calc_findings": calc,
        "queue_total": queues,
        "label_traced_to_threshold": labeled,
    }


def build_table(full: dict, generic_rec: dict) -> list[dict]:
    return [
        {
            "metric": "rows_total",
            "full": full["rows_total"],
            "generic": generic_rec["rows_total"],
        },
        {
            "metric": "rows_with_verified_quote",
            "full": full["rows_with_verified_quote"],
            "generic": generic_rec["rows_with_verified_quote"],
        },
        {
            "metric": "decisive_ratio",
            "full": full["decisive_ratio"],
            "generic": generic_rec["decisive_ratio"],
        },
        {
            "metric": "type_checkpoints_covered",
            "full": full["type_checkpoints_covered"],
            "generic": generic_rec["type_checkpoints_covered"],
        },
        {
            "metric": "calc_findings",
            "full": full["calc_findings"],
            "generic": generic_rec["calc_findings"],
        },
        {
            "metric": "queue_total",
            "full": full["queue_total"],
            "generic": generic_rec["queue_total"],
        },
        {
            "metric": "label_traced_to_threshold",
            "full": full["label_traced_to_threshold"],
            "generic": generic_rec["label_traced_to_threshold"],
        },
    ]


def markdown(table: list[dict], case_dir: Path) -> str:
    lines = [
        "| metric | full (本版策略) | generic (泛化摘要) |",
        "| --- | --- | --- |",
    ]
    for row in table:
        lines.append(f"| {row['metric']} | {row['full']} | {row['generic']} |")
    lines.append("")
    lines.append(f"复跑命令：`python3 scripts/contrast.py --case {case_dir} --work work`")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Local full-vs-generic contrast table.")
    parser.add_argument("--case", type=Path, required=True, help="example case directory (case.json + task.md + materials)")
    parser.add_argument("--work", type=Path, default=Path("work"))
    args = parser.parse_args(argv)

    full, notes = run_full(args.case)
    # generic strategy over the same documents (only the full-text docs)
    docs = []
    for a in full["appraisals"]:
        p = Path(a.get("source_path") or "")
        if p.is_file():
            docs.append(load_document(p, doc_id=a["doc_id"]))
    generic_rec = generic.generic_report(docs)
    table = build_table(full["appraisals"] and full_report(full["retrieval"], full["appraisals"]), generic_rec)
    args.work.mkdir(parents=True, exist_ok=True)
    (args.work / "contrast.json").write_text(
        json.dumps({"table": table, "generic": generic_rec, "note": "本地自建对照，非平台白板"}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(markdown(table, args.case))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())