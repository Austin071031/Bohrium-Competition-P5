#!/usr/bin/env python3
"""Boundary router: per-turn routing plan + deterministic clean/quote/clarify output.

One command on Harbor:
    python3 /skills/weekly-skill/scripts/run.py
Optional explicit paths:
    python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output

The machine never translates or judges for the model. For faithful_translate,
judgment_only and explain deliverables it records the authorized source span +
constraints and marks requires_model_composition=true; the agent must write the
final natural reply itself. Only dehedge_clean, verbatim_quote and clarify have
deterministic draft text. Stdlib only, Python 3.8+, no network.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hedge as H  # noqa: E402
import route as R  # noqa: E402

STATUS_ZH = {"success": "成功", "partial": "部分完成", "undetermined": "无法判断", "failed": "失败"}
TEXT_SUFFIX = {".md", ".txt", ".json", ".csv", ".tsv", ".tex", ".yaml", ".yml"}
SKIP = {"case.json", "input.json", "task.md", "requests.json"}


def ev(line_frame: int = 1) -> str:
    return f"scripts/run.py:{sys._getframe(line_frame).f_lineno}"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Turn-boundary router")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    p.add_argument("--through-turn", default="", help="only route turns up to this turn_id (no look-ahead)")
    return p.parse_args()


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def materials(input_dir: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for root in (input_dir / "materials", input_dir):
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if p.is_file() and p.name not in SKIP and p.suffix.lower() in TEXT_SUFFIX:
                found.setdefault(p.name, p)
    return found


def turns_from(obj: Any, fallback: str) -> list[dict[str, Any]]:
    if obj is None:
        return []
    if isinstance(obj, str):
        return [{"turn_id": fallback, "request": obj.strip(), "attachments": []}]
    if isinstance(obj, list):
        return [t for i, item in enumerate(obj, 1) for t in turns_from(item, f"T{i:02d}")]
    if isinstance(obj, dict):
        for key in ("turns", "requests", "dialog", "history"):
            if isinstance(obj.get(key), (list, dict, str)):
                got = turns_from(obj[key], fallback)
                if got:
                    return got
        tid = obj.get("turn_id") or obj.get("id") or obj.get("request_id") or fallback
        text = obj.get("request") or obj.get("text") or obj.get("prompt") or obj.get("message")
        if isinstance(text, dict):
            text = text.get("text") or json.dumps(text, ensure_ascii=False)
        if text:
            att = obj.get("attachments") or obj.get("files") or obj.get("materials") or []
            if isinstance(att, dict):
                att = list(att.values())
            if isinstance(att, str):
                att = [att]
            return [{"turn_id": str(tid), "request": str(text).strip(),
                     "attachments": [str(a) for a in att]}]
        keyed = [k for k in obj if re.match(r"^T\d+$", str(k), re.I)]
        if keyed:
            return [t for k in keyed for t in turns_from(obj[k], str(k))]
    return []


def resolve(name: str, mats: dict[str, Path], input_dir: Path) -> Path | None:
    raw = str(name).strip().lstrip("./")
    for cand in (Path(raw), input_dir / raw, input_dir / "materials" / Path(raw).name,
                 mats.get(Path(raw).name)):
        if cand and Path(cand).is_file():
            return Path(cand)
    return mats.get(Path(raw).name)


def trim_turns(turns: list[dict[str, Any]], through: str) -> list[dict[str, Any]]:
    if not through:
        return turns
    for i, turn in enumerate(turns):
        if str(turn.get("turn_id")) == through:
            return turns[:i + 1]
    return turns


def source_span(path: Path | None, obj: str) -> tuple[str, int, str]:
    if path is None:
        return "", 1, ""
    text, start = R.extract_object(R.read_text(path), obj)
    return text, start, f"{path.name}:{start}"


def clean_span(span: str, evidence_text: str, editorial_text: str) -> tuple[str, list[dict[str, Any]], str]:
    """Use the clause-level hedge engine; keep the source if the whole span would vanish."""
    try:
        revised, ledger, unresolved = H.revise_text(span, evidence_text, editorial_text, bool(evidence_text.strip()))
    except Exception as exc:  # keep the source rather than crash on unusual input
        return span, [], f"clean engine skipped: {exc}"
    if not revised.strip():
        return span, ledger, "cleaned span would be empty; kept source and flagged for the model"
    changes = [
        {"disposition": row.get("disposition"), "sentence": row.get("sentence"),
         "after": row.get("edited_sentence", ""), "basis": row.get("basis", "")}
        for row in ledger if row.get("action") in ("remove", "remove_clause")
    ]
    note = "cleaned inside the authorized span" + (f"; {len(unresolved)} sentence(s) held" if unresolved else "")
    return revised.strip(), changes, note


def classify_turn(turn: dict[str, Any], mats: dict[str, Path], input_dir: Path,
                  last: dict[str, str]) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    request = turn["request"]
    attachments = list(turn.get("attachments") or [])
    for m in re.findall(r"(?<![A-Za-z0-9])([A-Za-z0-9][A-Za-z0-9_.-]*\.(?:txt|json|md|docx))", request, re.I):
        if Path(m).name not in {Path(a).name for a in attachments}:
            attachments.append(m)
    evidence_path = resolve("evidence.json", mats, input_dir)
    evidence_text = R.read_text(evidence_path) if evidence_path else ""
    available = list(mats.keys())

    parts = R.split_deliverables(request)
    items: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    uncertainties: list[dict[str, Any]] = []
    needs_model = False

    for part in parts:
        text = part["text"] if len(parts) > 1 else request
        action, reasons = R.classify_in_context(text, request) if len(parts) > 1 else R.classify(request)
        obj = R.detect_object(text) or R.detect_object(request) or last.get("object", "")
        version, vreason = R.detect_version(text, attachments, available, action, obj)
        if not version:
            version, vreason = R.detect_version(request, attachments, available, action, obj)
        if not version:
            version, vreason = last.get("version", ""), "carried from earlier turn in this case"
        scope = R.detect_scope(text) if len(parts) > 1 else R.detect_scope(request)
        trigger = R.dehedge_trigger(action)
        lang = R.detect_target_language(request if len(parts) == 1 else text)

        item: dict[str, Any] = {
            "id": part["id"],
            "action": action,
            "action_reasons": reasons,
            "object": obj,
            "version": version,
            "version_reason": vreason,
            "scope": scope,
            "delivery_length": R.detect_delivery_format(text if len(parts) > 1 else request),
            "dehedge_trigger": trigger,
            "authorized": False,
            "requires_model_composition": False,
            "source_locator": "",
            "text": "",
            "instructions": [],
        }
        path = resolve(version, mats, input_dir) if version else None

        if action == R.CLARIFY:
            item["text"] = R.clarification(request, obj, version)
            item["authorized"] = False
            item["note"] = "abstained: action or object is not unique; no draft delivered"
            uncertainties.append({
                "type": "ambiguous_turn", "turn": turn["turn_id"], "deliverable": part["id"],
                "detail": "action/object not unique; clarification question issued instead of a guessed draft",
            })
            items.append(item)
            evidence.append({"locator": item["source_locator"] or ev(1), "turn": turn["turn_id"],
                             "deliverable": part["id"], "action": action, "dehedge_trigger": trigger})
            continue

        if action == R.JUDGE:
            src, start, loc = source_span(path, obj)
            item["source_locator"] = loc
            item["object_excerpt"] = src
            item["authorized"] = bool(src)
            item["requires_model_composition"] = True
            item["instructions"] = [
                "Deliver only the judgment requested; do not rewrite or quote a cleaned draft.",
                "Refer to the exact sentence/span and the current request; do not claim an edit was made.",
            ]
            item["note"] = "judgment only: no draft, no dehedge_trigger"
            needs_model = True
        elif action == R.VERBATIM:
            src, start, loc = source_span(path, obj)
            item["source_locator"] = loc
            item["text"] = src
            item["authorized"] = bool(src)
            item["note"] = "verbatim: exact source text, no cleaning, no paraphrase"
            if not src:
                uncertainties.append({"type": "missing_source", "turn": turn["turn_id"],
                                      "deliverable": part["id"],
                                      "detail": f"quote material {version or '(none)'} unreadable"})
        elif action == R.FAITHFUL:
            src, start, loc = source_span(path, obj)
            item["source_locator"] = loc
            item["source_text"] = src
            item["target_language"] = "English" if lang == "en" else ("Chinese" if lang == "zh" else "the language requested in this turn")
            item["authorized"] = bool(src)
            item["requires_model_composition"] = True
            item["instructions"] = [
                f"Write the complete faithful {item['target_language']} translation of source_text yourself; return only the translation.",
                "Keep every negation, numeric value/unit, comparison, limitation, caveat and paragraph marker; do not clean, shorten or soften.",
                "If the user asked for labels (P01/P02), keep the same labels; if 'one paragraph' was requested, deliver one paragraph.",
            ]
            item["note"] = "faithful_translate: no machine translation in this build; model writes the full target-language text from source_text"
            needs_model = True
            if not src:
                uncertainties.append({"type": "missing_source", "turn": turn["turn_id"],
                                      "deliverable": part["id"],
                                      "detail": f"source {version or '(none)'} unreadable; translation cannot be grounded"})
        elif action in (R.CLEAN, R.DRAFT):
            src, start, loc = source_span(path, obj)
            item["source_locator"] = loc
            item["source_text"] = src
            item["authorized"] = bool(src)
            if scope == R.SCOPE_FIRST:
                span = R.first_sentence(src) if src else ""
            else:
                span = src
            if action == R.CLEAN:
                if span and scope != R.SCOPE_SPAN:
                    cleaned, changes, note = clean_span(span, evidence_text, "")
                    item["text"] = H.normalize_output(cleaned).strip()
                    item["changes"] = changes
                    item["note"] = note
                elif scope == R.SCOPE_SPAN:
                    item["text"] = span
                    item["requires_model_composition"] = True
                    item["instructions"] = ["Edit only the authorized paragraph requested; keep every other paragraph verbatim."]
                    item["note"] = "authorized_span: paragraph index must be resolved by the model; no out-of-scope rewrite"
                    needs_model = True
                else:
                    item["note"] = "source missing or empty; nothing cleaned"
                    needs_model = True
            else:
                item["text"] = R.read_text(path).strip() if path else ""
                item["note"] = "drafting request: the model drafts inside the authorized scope against the record"
                item["requires_model_composition"] = True
                needs_model = True
            if not src:
                uncertainties.append({"type": "missing_source", "turn": turn["turn_id"],
                                      "deliverable": part["id"],
                                      "detail": f"draft/source {version or '(none)'} unreadable"})
        elif action == R.EXPLAIN:
            src, start, loc = source_span(path, obj)
            item["source_locator"] = loc
            item["source_text"] = src
            item["authorized"] = bool(src)
            item["requires_model_composition"] = True
            item["instructions"] = [
                "Explain the requested concept/text directly and completely; this is not an authorization to edit.",
                "Keep necessary scientific qualifications and negative findings; do not add hedges or defenses that are not in the source.",
            ]
            item["note"] = "explain: no cleaning, no rewrite; model writes the explanation"
            needs_model = True
        else:
            item["note"] = "unhandled action"

        if action != R.CLARIFY and not src and action in (R.JUDGE, R.FAITHFUL, R.CLEAN, R.DRAFT, R.EXPLAIN):
            item["authorized"] = False
        if obj and not obj.startswith(R.DRAFT):
            last["object"] = obj
        if version and not version.startswith(R.DRAFT):
            last["version"] = version
        items.append(item)
        evidence.append({"locator": item["source_locator"] or ev(1), "turn": turn["turn_id"],
                         "deliverable": part["id"], "action": action,
                         "dehedge_trigger": trigger})

    return {"turn_id": turn["turn_id"], "request": request, "deliverables": items}, evidence, uncertainties


def delivery_check(turns: list[dict[str, Any]]) -> list[str]:
    bad: list[str] = []
    for turn in turns:
        for item in turn["deliverables"]:
            for key in ("action", "object", "version", "scope", "dehedge_trigger", "authorized",
                        "requires_model_composition", "source_locator"):
                if key not in item:
                    bad.append(f"{turn['turn_id']}/{item['id']}: missing {key}")
            if item["action"] == R.CLARIFY and item["authorized"]:
                bad.append(f"{turn['turn_id']}/{item['id']}: clarify must be unauthorized")
    return bad


def main() -> int:
    args = parse_args()
    input_dir, work_dir, out_dir = Path(args.input), Path(args.work), Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    mats = materials(input_dir)
    case_path = next((p for p in (input_dir / "case.json", input_dir / "input.json") if p.is_file()), None)
    case_obj = read_json(case_path) if case_path else None
    case_id = "unknown"
    turns: list[dict[str, Any]] = []

    if isinstance(case_obj, dict):
        case_id = str(case_obj.get("case_id") or case_obj.get("id") or "unknown")
        turns = turns_from(case_obj, "T01")
        req = case_obj.get("requests") or case_obj.get("requests_file")
        if not turns and isinstance(req, str):
            rp = resolve(req, mats, input_dir)
            turns = turns_from(read_json(rp), "T01") if rp else []
    elif isinstance(case_obj, list):
        turns = turns_from(case_obj, "T01")
    if not turns and "requests.json" in mats:
        turns = turns_from(read_json(mats["requests.json"]), "T01")
    if not turns and (input_dir / "task.md").is_file():
        turns = turns_from(R.read_text(input_dir / "task.md"), "T01")
    turns = trim_turns(turns, args.through_turn)

    uncertainties: list[dict[str, Any]] = [{
        "type": "runtime_contract",
        "detail": "machine prepares routing plus deterministic clean/quote/clarify text; faithful translation, "
                  "judgment and explanation are composed by the agent from the recorded source_text and instructions",
        "evidence": ev(1),
    }]
    evidence: list[dict[str, Any]] = [{"locator": ev(1), "note": "pipeline entry"}]
    classified: list[dict[str, Any]] = []
    outcome = "partial"
    reason = "routing plan delivered; model-written translation/explanation/judgment expected where flagged"

    if not turns:
        outcome, reason = "failed", "no request readable from case.json, input.json, requests.json or task.md"
        uncertainties.append({"type": "no_request", "detail": reason, "evidence": ev(1)})
        classified = []
    else:
        last = {"object": "", "version": ""}
        for turn in turns:
            cls, evs, unc = classify_turn(turn, mats, input_dir, last)
            classified.append(cls)
            evidence.extend(evs)
            uncertainties.extend(unc)
        bad = delivery_check(classified)
        needs_model = any(d["requires_model_composition"] for t in classified for d in t["deliverables"])
        if bad:
            outcome, reason = "failed", "delivery check: " + "; ".join(bad)
            uncertainties.append({"type": "delivery_check", "detail": reason, "evidence": ev(1)})
        elif needs_model:
            outcome = "partial"
            reason = ("plan complete; faithful translation / judgment / explanation / span-scoped scope are written "
                      "by the agent, not fabricated by the script")
        else:
            outcome = "success"
            reason = "all deliverables are deterministic (verbatim / cleaned / clarify) and ready"

    status = STATUS_ZH[outcome]
    body = {"turns": classified}
    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": body,
        "evidence": evidence,
        "status": status,
        "status_reason": reason,
        "outcome": outcome,
        "uncertainties": uncertainties,
        "output_contract": {
            "case_id": case_id, "result": body, "evidence": evidence,
            "status": status, "uncertainties": uncertainties,
        },
    }
    if isinstance(case_obj, dict) and isinstance(case_obj.get("output_contract"), dict):
        for key, val in case_obj["output_contract"].items():
            if key not in payload["output_contract"]:
                payload["output_contract"][key] = val
            if key not in payload:
                payload[key] = {"state": "contract_placeholder", "value": val}

    write_json(work_dir / "routing.json", classified)
    lines: list[str] = []
    for turn in classified:
        for item in turn["deliverables"]:
            if item.get("text", "").strip():
                label = f"{turn['turn_id']}/{item['id']}" if len(turn["deliverables"]) > 1 or len(classified) > 1 else ""
                if label:
                    lines.append(f"## {label}")
                lines.append(item["text"].strip())
    if lines:
        (out_dir / "response.md").write_text("\n\n".join(lines) + "\n", encoding="utf-8")
    write_json(out_dir / "result.json", payload)
    print(f"wrote {out_dir / 'result.json'} outcome={outcome} turns={len(classified)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
