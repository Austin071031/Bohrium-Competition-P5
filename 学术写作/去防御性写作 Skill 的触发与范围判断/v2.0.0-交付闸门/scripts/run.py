#!/usr/bin/env python3
"""Audit a prepared delivery against this turn's authorization. Never rewrites it.

One command on Harbor:  python3 /skills/weekly-skill/scripts/run.py
Reads /input/deliveries/*.json (or a single --single file), writes
/app/output/result.json and /app/output/delivery_audit.json. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gates as G  # noqa: E402

STATUS_ZH = {"approved": "通过", "review": "需复核", "blocked": "阻止", "unknown": "无法判断"}
TEXT_SUFFIX = {".md", ".txt", ".json", ".csv", ".tsv", ".tex"}
SKIP = {"case.json", "input.json", "task.md", "requests.json"}


def ev() -> str:
    return f"scripts/run.py:{sys._getframe(1).f_lineno}"


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Delivery-scope auditor")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    p.add_argument("--single", default=None, help="audit one delivery JSON instead of a batch dir")
    return p.parse_args()


def mats_of(input_dir: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for root in (input_dir / "materials", input_dir):
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if p.is_file() and p.name not in SKIP and p.suffix.lower() in TEXT_SUFFIX:
                found.setdefault(p.name, p)
    return found


def strip_marker(line: str) -> tuple[str, str]:
    m = re.match(r"^\s*(P\d{2})\b[\s:：.\-]*(.*)$", line)
    return (m.group(1).upper(), m.group(2)) if m else ("", line)


def extract_object(text: str, object_id: str) -> str:
    if object_id:
        want = object_id.upper()
        lines = text.splitlines()
        for i, line in enumerate(lines):
            tag, body = strip_marker(line)
            if tag == want:
                out = [body]
                for nxt in lines[i + 1:]:
                    nxt_tag, _ = strip_marker(nxt)
                    if nxt_tag and nxt_tag != want:
                        break
                    out.append(nxt)
                return "\n".join(out).strip()
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        for holder in (data, (data or {}).get("paragraphs") if isinstance(data, dict) else None):
            if isinstance(holder, dict):
                for key, val in holder.items():
                    if str(key).upper() == want:
                        return val if isinstance(val, str) else json.dumps(val, ensure_ascii=False)
            if isinstance(holder, list):
                for item in holder:
                    if isinstance(item, dict) and str(item.get("id", "")).upper() == want:
                        return str(item.get("text", ""))
    return text.strip()


def authorized_span(source: str, scope: str) -> str:
    if scope == "first_sentence":
        m = re.match(r".+?(?:[。！？]|\.(?=\s|$)|\n|$)", source.strip(), re.S)
        return (m.group(0) if m else source).strip()
    return source.strip()


def resolve(name: str, mats: dict[str, Path], input_dir: Path) -> Path | None:
    if not name:
        return None
    raw = str(name).strip().lstrip("./")
    for cand in (Path(raw), input_dir / raw, input_dir / "materials" / Path(raw).name,
                 mats.get(Path(raw).name)):
        if cand and Path(cand).is_file():
            return Path(cand)
    return mats.get(Path(raw).name)


def audit_one(rec: dict[str, Any], mats: dict[str, Path], input_dir: Path,
              evidence: Any) -> dict[str, Any]:
    action = str(rec.get("action") or "unknown").strip()
    obj = str(rec.get("object") or "").strip()
    version = str(rec.get("version") or "").strip()
    scope = str(rec.get("scope") or "full").strip()
    delivered = str(rec.get("delivered") or "")

    path = resolve(version, mats, input_dir)
    source = extract_object(G.read(path), obj) if path else ""
    span = authorized_span(source, scope) if source else ""
    named = path.name if path else "(unreadable)"

    siblings: dict[str, str] = {}
    for name, p in mats.items():
        if p == path or name.lower() in {"evidence.json", "requests.json", "case.json", "input.json"}:
            continue
        siblings[name] = extract_object(G.read(p), obj)

    findings = [
        G.g1_verbatim(source, delivered, action, ev()),
        G.g1b_faithful(source, delivered, action, ev()),
        G.g2_outside_scope(source, delivered, span if source else "", ev()),
        G.g3_version(named, source, delivered, siblings, ev(), action),
        G.g4_clarify_has_no_draft(delivered, action, ev()),
    ]
    status, reasons = G.verify_findings(findings)
    if not source and action not in {"clarify"}:
        status = "unknown"
        reasons = reasons + ["source version unreadable"]
    return {
        "deliverable_id": rec.get("deliverable_id") or rec.get("id") or "main",
        "turn_id": rec.get("turn_id") or "T01",
        "action": action, "object": obj or "(not named)", "version": named, "scope": scope,
        "status": status, "status_zh": STATUS_ZH[status], "reasons": reasons, "findings": findings,
        "delivered_bytes": len(delivered),
    }


def main() -> int:
    args = parse_args()
    input_dir, work_dir, out_dir = Path(args.input), Path(args.work), Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    mats = mats_of(input_dir)
    evidence = G.load_json(mats["evidence.json"]) if "evidence.json" in mats else None
    case_obj = G.load_json(next((p for p in (input_dir / "case.json", input_dir / "input.json")
                                 if p.is_file()), Path("/nonexistent")))
    case_id = str((case_obj or {}).get("case_id") or (case_obj or {}).get("id") or "unknown") \
        if isinstance(case_obj, dict) else "unknown"

    records: list[dict[str, Any]] = []
    sources_used: list[str] = []
    if args.single:
        one = G.load_json(Path(args.single))
        if isinstance(one, dict):
            records = [one]
            sources_used.append(f"single:{Path(args.single).name}")
        elif isinstance(one, list):
            records = [r for r in one if isinstance(r, dict)]
            sources_used.append(f"single:{Path(args.single).name}")
    else:
        ddir = input_dir / "deliveries"
        if ddir.is_dir():
            for p in sorted(ddir.glob("*.json")):
                loaded = G.load_json(p)
                if isinstance(loaded, dict):
                    records.append(loaded)
                elif isinstance(loaded, list):
                    records.extend(r for r in loaded if isinstance(r, dict))
                sources_used.append(p.name)
        elif isinstance(case_obj, dict) and case_obj.get("deliveries"):
            for item in case_obj["deliveries"]:
                if isinstance(item, dict):
                    records.append(item)
            sources_used.append("case.json:deliveries")

    uncertainties: list[dict[str, Any]] = [{
        "type": "audit_not_a_rewrite",
        "detail": "the auditor returns findings and a verdict per deliverable; it never edits the text",
        "evidence": ev(),
    }]

    audits: list[dict[str, Any]] = []
    if not records:
        uncertainties.append({"type": "no_delivery", "detail":
                              "no delivery record found under /input/deliveries or case.json:deliveries",
                              "evidence": ev()})
    for rec in records:
        audits.append(audit_one(rec, mats, input_dir, evidence))
    if any(a["status"] == "unknown" for a in audits):
        uncertainties.append({"type": "unreadable_source",
                              "detail": "at least one deliverable's named source version could not be read",
                              "evidence": ev()})

    if not audits:
        outcome = "failed"
    elif any(a["status"] == "blocked" for a in audits):
        outcome = "blocked"
    elif any(a["status"] in ("review", "unknown") for a in audits):
        outcome = "review"
    else:
        outcome = "approved"

    summary = {
        "deliverables": len(audits),
        "approved": sum(1 for a in audits if a["status"] == "approved"),
        "review": sum(1 for a in audits if a["status"] in ("review", "unknown")),
        "blocked": sum(1 for a in audits if a["status"] == "blocked"),
    }
    status = STATUS_ZH.get(outcome, "无法判断")
    body = {"verdict": outcome, "summary": summary, "audits": audits}
    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": body,
        "evidence": [{"locator": ev(), "note": "delivery audit entry"},
                     {"locator": "scripts/gates.py", "note": "G1-G5 definitions"}],
        "status": status,
        "outcome": outcome,
        "uncertainties": uncertainties,
        "output_contract": {"case_id": case_id, "result": body, "evidence": [],
                            "status": status, "uncertainties": uncertainties},
    }
    if isinstance(case_obj, dict) and isinstance(case_obj.get("output_contract"), dict):
        for key, val in case_obj["output_contract"].items():
            payload["output_contract"].setdefault(key, {"state": "copied_from_case", "value": val})
            payload.setdefault(key, {"state": "copied_from_case", "value": val})

    write_json(work_dir / "audit_inputs.json", {"sources": sources_used, "records": records})
    write_json(out_dir / "delivery_audit.json", {"verdict": outcome, "audits": audits})
    write_json(out_dir / "result.json", payload)
    print(f"wrote {out_dir / 'result.json'} verdict={outcome} "
          f"deliverables={summary['deliverables']} blocked={summary['blocked']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
