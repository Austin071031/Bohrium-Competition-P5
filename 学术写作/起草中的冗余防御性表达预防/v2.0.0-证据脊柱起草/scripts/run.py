#!/usr/bin/env python3
"""Evidence-spine discussion synthesis entrypoint.

Pipeline: read case + materials -> build typed evidence spine -> synthesize a
four-layer discussion (findings; design; scope and scale-up; open questions and
next steps) -> verify five properties (open-question integrity, caveat support, anchor
fidelity, hedge/polarity fidelity, coverage and delivery) -> write naturals.

Usage on Harbor (no flags needed):

    python3 /skills/weekly-skill/scripts/run.py

Explicit paths (local runs):

    python3 scripts/run.py --input examples/synthetic --work /tmp/work --output /tmp/out

Stdlib only (Python 3.8+), no network. Writes result.json, discussion.md and
verification_report.json; status is honest (`complete` / `partial` / `failed`).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compose  # noqa: E402
import spine  # noqa: E402
import verify  # noqa: E402

PARTS_PATH = "scripts/run.py"


def ev(depth: int = 1) -> str:
    return f"{PARTS_PATH}:{sys._getframe(depth).f_lineno}"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Synthesize an evidence-anchored discussion draft")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    return p.parse_args()


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prefill(case: dict[str, Any], filled: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    raw = case.get("output_contract")
    keys: list[str] = []
    if isinstance(raw, dict) and raw:
        if isinstance(raw.get("fields"), list):
            keys = [str(x) for x in raw["fields"]]
        elif isinstance(raw.get("required"), list):
            keys = [str(x) for x in raw["required"]]
        else:
            keys = [str(k) for k in raw.keys() if k not in {"fields", "required", "optional"}]
    for key in ("case_id", "target_product", "verification_report", "status", "uncertainty",
                "sources", "change_records", "outcome"):
        if key not in keys:
            keys.append(key)
    out: dict[str, Any] = {}
    drafts: dict[str, Any] = {}
    missing: list[str] = []
    for key in keys:
        if key in filled and filled[key] not in (None, "", [], {}):
            out[key] = filled[key]
            continue
        original = raw.get(key) if isinstance(raw, dict) else None
        if original not in (None, "", [], {}):
            out[key] = original
            drafts[key] = {"state": "draft", "observed": original,
                           "note": "kept from case output_contract; not independently verified"}
        else:
            out[key] = None
            drafts[key] = {"state": "draft", "observed": None, "note": "not determined from materials"}
            missing.append(key)
    return out, drafts, missing


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    case, case_path, case_err = spine.load_case(input_dir)
    task_text = spine.task_text_of(case, input_dir)
    case_id, case_id_draft = spine.case_id_of(case)

    files, gaps = spine.collect_materials(case, input_dir, case_path)
    records: list[dict[str, Any]] = []
    sources: list[str] = []
    materials_chunks: list[str] = []
    for path in files:
        sources.append(str(path))
        records.extend(spine.numbered_lines(path))
        try:
            materials_chunks.append(spine.read_text(path))
        except OSError:
            pass
    if case_path:
        sources.insert(0, str(case_path))
    task_path = input_dir / "task.md"
    if task_path.is_file():
        sources.insert(1 if case_path else 0, str(task_path))
    if case_err:
        gaps.append(case_err)
    if not task_text.strip():
        gaps.append("task text is missing or empty")
    if not files:
        gaps.append("no material files were found under the input directory")

    lang = spine.detect_language(case, task_text, records)
    minimum, maximum = spine.detect_range(case, task_text)
    materials_text = "\n".join(materials_chunks)

    spine_obj = spine.build_spine(case, files, records)
    units = spine_obj.get("units", [])

    # First pass: light natural smoothing (meaning-preserving). If anchor or
    # hedge verification fails, fall back to strictly verbatim units.
    result = compose.compose(spine_obj, lang, minimum, maximum, verbatim=False)
    report = verify.audit(result["text"], spine_obj, materials_text, lang,
                          minimum, maximum, result["word_count"],
                          has_table=verify.has_table(result["text"]))
    verbatim_used = False
    if not report["passed"]:
        strict = compose.compose(spine_obj, lang, minimum, maximum, verbatim=True)
        strict_report = verify.audit(strict["text"], spine_obj, materials_text, lang,
                                     minimum, maximum, strict["word_count"],
                                     has_table=verify.has_table(strict["text"]))
        if strict_report["passed"] or len(strict_report["findings"]) < len(report["findings"]):
            result, report, verbatim_used = strict, strict_report, True

    text = result["text"].strip()
    discussion_path = output / "discussion.md"
    discussion_path.write_text(text + "\n", encoding="utf-8")
    count = result["word_count"]

    report_payload = {
        "passed": report["passed"],
        "findings": report["findings"],
        "counts": report["counts"],
        "word_count": count,
        "verbatim_fallback": verbatim_used,
        "spine_origin": spine_obj.get("origin"),
        "spine_counts": spine.spine_counts(spine_obj),
        "evidence": ev(),
    }
    write_json(output / "verification_report.json", report_payload)
    write_json(work / "spine.json", spine_obj)

    limits: list[str] = list(gaps)
    if case_id_draft:
        limits.append("case_id was not provided; used 'unknown' (draft)")
    if minimum is not None and count < minimum:
        limits.append(f"draft is {count} units, below the requested minimum {minimum}")
    if maximum is not None and count > maximum:
        limits.append(f"draft is {count} units, above the requested maximum {maximum}")
    if verify.has_table(text):
        limits.append("draft body appears to contain a table; a source or self-assessment table is forbidden")
    if not report["passed"]:
        limits.append("verification did not pass: " + "; ".join(
            sorted({f"{f['code']} {f['detail']}" for f in report["findings"]}))[:600])

    if not units:
        status = "failed" if case_err else "partial"
        reason = "No typed claims could be extracted from the materials; nothing was synthesized."
    elif not report["passed"]:
        status = "partial"
        codes = ", ".join(sorted({f["code"] for f in report["findings"]}))
        reason = f"Verification found outstanding issues ({codes}); see verification_report.json."
    elif minimum is not None and count < minimum:
        status, reason = "partial", f"Draft is short of the minimum ({count} < {minimum}) and no further grounded units remained."
    elif maximum is not None and count > maximum:
        status, reason = "partial", f"Draft exceeds the maximum ({count} > {maximum})."
    else:
        status = "complete"
        reason = ("Verified: unverified items stay open questions, no unsupported caveats, "
                  "all anchors/hedges/negative polarity preserved, coverage and range met.")

    uncertainties: list[dict[str, Any]] = [{"type": "material_gap", "detail": g} for g in gaps]
    if case_id_draft:
        uncertainties.append({"type": "draft", "field": "case_id", "detail": "case_id missing in case.json"})
    for f in report["findings"]:
        uncertainties.append({"type": "verification_finding", "code": f["code"], "detail": f["detail"]})
    for note in limits:
        if note.startswith("draft is"):
            uncertainties.append({"type": "delivery", "detail": note})

    change_records = [{
        "action": "synthesized a four-layer discussion directly from the typed evidence spine and verified it",
        "artifact": "discussion.md",
        "evidence": ev(),
        "units": len(units),
        "optional_topup": len(result.get("optional_used", [])),
        "verbatim_fallback": verbatim_used,
    }]
    target_product = {
        "path": str(discussion_path), "format": "markdown", "genre": "discussion",
        "language": lang, "word_count": count, "word_min": minimum, "word_max": maximum,
        "verified": report["passed"], "evidence": ev(),
    }

    filled = {
        "case_id": case_id,
        "target_product": target_product,
        "verification_report": report_payload,
        "status": status,
        "uncertainty": uncertainties,
        "sources": sources,
        "change_records": change_records,
        "outcome": status,
    }
    contract, drafts, missing = prefill(case, filled)

    result_json: dict[str, Any] = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "outcome": status,
        "output_contract": contract,
        "target_product": target_product,
        "verification_report": report_payload,
        "uncertainty": uncertainties,
        "sources": sources,
        "change_records": change_records,
        "limits": limits,
    }
    if drafts:
        result_json["draft_fields"] = drafts
    if missing:
        result_json["contract_missing"] = missing

    errors: list[str] = []
    if not discussion_path.is_file() or discussion_path.stat().st_size == 0:
        errors.append("discussion.md was not written")
    for key in ("case_id", "output_contract", "status"):
        if result_json.get(key) in (None, ""):
            errors.append(f"result.json missing field {key}")
    if errors:
        result_json["status"] = "failed" if result_json["status"] == "failed" else "partial"
        result_json["outcome"] = result_json["status"]
        result_json["status_reason"] = f"{reason} Delivery: " + "; ".join(errors)
        result_json["limits"] = limits + errors

    write_json(output / "result.json", result_json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
