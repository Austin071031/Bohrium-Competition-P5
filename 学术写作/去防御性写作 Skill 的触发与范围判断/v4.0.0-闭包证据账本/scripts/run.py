#!/usr/bin/env python3
"""Turn ledger: hash-anchored material ledger, per-deliverable closures, audit.

One command on Harbor:
    python3 /skills/weekly-skill/scripts/run.py
Optional explicit paths:
    python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output
Verify an agent-composed reply against the closures:
    python3 /skills/weekly-skill/scripts/run.py --replies /app/work/replies.json

Deterministic actions (verbatim_quote, dehedge_clean, clarify) ship a certified
reply. Model-composed actions (faithful_translate, judgment_only, explain,
draft) get an authorized source span + a machine-checkable compose brief; the
agent writes the reply and runs --replies to get pass/fail with repair hints.
Stdlib only, Python 3.8+, no network.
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
import ledger as L  # noqa: E402
import route as R  # noqa: E402

STATUS_ZH = {"success": "成功", "partial": "部分完成", "undetermined": "无法判断", "failed": "失败"}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Turn ledger")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    p.add_argument("--through-turn", default="", help="only process turns up to this turn_id")
    p.add_argument("--replies", default="", help="audit agent-composed replies against closures")
    p.add_argument("--request", default="", help="single current turn request; never reads future turns")
    p.add_argument("--attachment", action="append", default=[], help="attachment file name of this turn")
    p.add_argument("--turn-id", default="", help="turn id used with --request (auto T01, T02... when omitted)")
    return p.parse_args()


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def turns_from(obj: Any, fallback: str) -> list:
    if obj is None:
        return []
    if isinstance(obj, str):
        return [{"turn_id": fallback, "request": obj.strip(), "attachments": []}]
    if isinstance(obj, list):
        return [t for i, item in enumerate(obj, 1) for t in turns_from(item, f"T{i:02d}")]
    if isinstance(obj, dict):
        for key in ("turns", "requests", "dialog", "history", "conversation", "messages"):
            val = obj.get(key)
            # "requests": "materials/requests.json" is a file pointer, not a request.
            if isinstance(val, str) and re.search(r"\.(?:json|txt|md)$", val.strip(), re.I):
                continue
            if isinstance(val, (list, dict, str)):
                got = turns_from(val, fallback)
                if got:
                    return got
        tid = obj.get("turn_id") or obj.get("request_id") or obj.get("id") or fallback
        text = (obj.get("request") or obj.get("text") or obj.get("prompt") or obj.get("message")
                or obj.get("content") or obj.get("user_request") or obj.get("query"))
        if isinstance(text, dict):
            text = text.get("text") or json.dumps(text, ensure_ascii=False)
        if text:
            att = (obj.get("attachments") or obj.get("files") or obj.get("materials")
                   or obj.get("attachment") or [])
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


def trim_turns(turns: list, through: str) -> list:
    if not through:
        return turns
    for i, t in enumerate(turns):
        if str(t.get("turn_id")) == through:
            return turns[:i + 1]
    return turns


def hedge_fn(span: str, evidence_text: str) -> str:
    try:
        revised, _ledger, _unresolved = H.revise_text(
            span, evidence_text, "", bool(evidence_text.strip())
        )
        return H.normalize_output(revised).strip()
    except Exception:
        return ""


def process_turn(turn: dict, ledger_data: dict, input_dir: Path, last: dict,
                 budget: dict) -> tuple[dict, list, list]:
    request = turn["request"]
    attachments = list(turn.get("attachments") or [])
    for m in re.findall(r"(?<![A-Za-z0-9])([A-Za-z0-9][A-Za-z0-9_.-]*\.(?:txt|json|md))", request, re.I):
        if Path(m).name not in {Path(a).name for a in attachments}:
            attachments.append(m)
    evidence_text = L.read_text(input_dir / "materials" / "evidence.json") if (input_dir / "materials" / "evidence.json").is_file() else ""

    parts = R.split_deliverables(request)
    items: list = []
    evidence: list = []
    uncertainties: list = []
    for part in parts:
        text = part["text"] if len(parts) > 1 else request
        action, reasons = R.classify_in_context(text, request) if len(parts) > 1 else R.classify(request)
        obj = R.detect_object(text) or R.detect_object(request) or last.get("object", "")
        version, vreason = L.resolve_version(text, attachments, ledger_data, action, obj)
        if not version:
            version, vreason = last.get("version", ""), "carried from earlier turn in this case"
        scope = R.detect_scope(text) if len(parts) > 1 else R.detect_scope(request)
        delivery_length = R.detect_delivery_format(text if len(parts) > 1 else request)
        trigger = R.dehedge_trigger(action)
        eligible = L.chunks_of(ledger_data, version, obj, scope) if version else []
        src = "\n".join(c["text"] for c in eligible)
        target_lang = L.infer_target_language(text if len(parts) > 1 else request, src)

        item: dict[str, Any] = {
            "id": part["id"],
            "action": action,
            "action_reasons": reasons,
            "object": obj,
            "version": version,
            "version_reason": vreason,
            "scope": scope,
            "delivery_length": delivery_length,
            "dehedge_trigger": trigger,
            "authorized": bool(eligible) and action != R.CLARIFY,
            "requires_model_composition": action in L.MODEL_ACTIONS,
            "source_locator": eligible[0]["locator"] if eligible else "",
            "source_text": src,
            "eligible_chunks": [{"id": c["id"], "locator": c["locator"], "sha256": c["sha256"]} for c in eligible],
            "text": "",
            "instructions": [],
        }
        if action == R.CLARIFY:
            item["authorized"] = False

        labels_required = L.require_labels(text if len(parts) > 1 else request)
        if action in ("verbatim_quote", "dehedge_clean", "clarify"):
            hf = (lambda span: hedge_fn(span, evidence_text)) if action == R.CLEAN else None
            comp = L.compose_deterministic(action, eligible, scope, target_lang, budget,
                                           request, obj, version, hf, labels_required)
            item["text"] = comp["reply_text"]
            item["closure"] = {
                "eligible_chunks": [c["id"] for c in eligible],
                "chunk_hashes": {c["id"]: c["sha16"] for c in eligible},
                "chosen_candidate": comp["chosen_candidate"],
                "certified": comp["certified"],
                "attempts": comp["attempts"],
                "checks": comp["checks"],
                "summary": L.summarize_checks(comp["checks"]),
                "unresolved_violations": comp["unresolved_violations"],
            }
            if action == R.CLEAN:
                item["note"] = "bounded clause-level cleaning inside the authorized span"
            elif action == R.VERBATIM:
                item["note"] = "verbatim: exact source chunk, no cleaning, no paraphrase"
            else:
                item["note"] = "abstained: action or object is not unique; no draft delivered"
                uncertainties.append({
                    "type": "ambiguous_turn", "turn": turn["turn_id"], "deliverable": part["id"],
                    "detail": "action/object not unique; clarification question issued instead of a guessed draft",
                })
        elif action in L.MODEL_ACTIONS:
            brief = L.compose_brief(action, request, eligible, obj, version, scope,
                                    target_lang, delivery_length, labels_required)
            item["compose_brief"] = brief
            item["target_language"] = target_lang or "same as source"
            item["instructions"] = brief.get("do", []) + ["[avoid] " + x for x in brief.get("do_not", [])]
            item["closure"] = {
                "eligible_chunks": [c["id"] for c in eligible],
                "chunk_hashes": {c["id"]: c["sha16"] for c in eligible},
                "certified": None,
                "summary": {"overall": "pending_model_composition"},
            }
            if action == R.FAITHFUL:
                item["note"] = "faithful_translate: model writes the target-language reply; run --replies to audit it"
            elif action == R.JUDGE:
                item["note"] = "judgment_only: answer only the judgment; no rewrite"
            elif action == R.EXPLAIN:
                item["note"] = "explain: explain only; no cleaning or rewrite"
            else:
                item["note"] = "draft: model drafts inside the authorized scope"
            uncertainties.append({
                "type": "model_composition", "turn": turn["turn_id"], "deliverable": part["id"],
                "action": action,
                "detail": f"{action} reply is composed by the agent from source_text + compose_brief; audit with --replies",
            })
        else:
            item["note"] = "unhandled action"
            item["closure"] = {"eligible_chunks": [c["id"] for c in eligible], "certified": None,
                               "summary": {"overall": "unknown_action"}}

        if obj and not obj.startswith("P0"):
            last["object"] = obj
        elif obj:
            last["object"] = obj
        if version:
            last["version"] = version
        items.append(item)
        evidence.append({"turn": turn["turn_id"], "deliverable": part["id"], "action": action,
                         "locator": item["source_locator"],
                         "chunks": [c["id"] for c in eligible],
                         "dehedge_trigger": trigger,
                         "authorized": item["authorized"],
                         "closure": item["closure"].get("summary", {}).get("overall")})
    return {"turn_id": turn["turn_id"], "request": request, "deliverables": items}, evidence, uncertainties


def audit_replies(replies_path: Path, closures_path: Path, out_dir: Path) -> int:
    replies = read_json(replies_path)
    closures = read_json(closures_path)
    if replies is None or closures is None:
        payload = {"status": "failed", "detail": "replies or closures file unreadable", "audits": []}
        write_json(out_dir / "reply_audit.json", payload)
        print("reply audit failed: unreadable input", file=sys.stderr)
        return 0
    by_key = {f"{c['turn_id']}/{c['deliverable_id']}": c for c in closures.get("closures", [])}
    audits = []
    for rep in replies.get("replies", []):
        key = f"{rep.get('turn_id')}/{rep.get('deliverable_id')}"
        rec = by_key.get(key)
        if not rec:
            audits.append({"key": key, "status": "fail", "checks": [
                {"id": "R0_known_deliverable", "status": "fail",
                 "detail": "no closure for this turn/deliverable; check turn_id/deliverable_id"}]})
            continue
        checks = L.constraints(rec["action"], rep.get("reply", ""), rec["eligible_chunks"],
                               rec["scope"], rec.get("target_language", ""), rec.get("budget", {}),
                               bool(rec.get("labels_required")))
        s = L.summarize_checks(checks)
        audits.append({"key": key, "action": rec["action"], "status": s["overall"], "summary": s,
                       "checks": checks, "hint": L.audit_summary_text(rec["action"], checks)})
    payload = {"schema": "reply-audit/v1", "replies_file": str(replies_path),
               "overall": "fail" if any(a["status"] == "fail" for a in audits) else "pass",
               "audits": audits}
    write_json(out_dir / "reply_audit.json", payload)
    print(f"wrote {out_dir / 'reply_audit.json'} overall={payload['overall']} audits={len(audits)}",
          flush=True)
    return 0


def print_digest(classified: list, out_dir: Path, only_turn: str = "") -> None:
    """Compact stdout digest so the agent can act without re-reading large JSON."""
    for turn in classified:
        if only_turn and str(turn["turn_id"]) != str(only_turn):
            continue
        for d in turn["deliverables"]:
            tag = f"{turn['turn_id']}/{d['id']}"
            print(f"[{tag}] action={d['action']} object={d['object'] or '-'} "
                  f"version={d['version'] or '-'} scope={d['scope']} authorized={d['authorized']}")
            if d.get("text", "").strip():
                print(f"[{tag}] CERTIFIED REPLY (copy verbatim):")
                print(d["text"].strip())
            brief = d.get("compose_brief")
            if brief:
                print(f"[{tag}] COMPOSE BRIEF for {d['action']} -> {brief['target_language']} "
                      f"(length={brief['delivery_length']})")
                if brief.get("must_include"):
                    print("  must_include numbers: " + ", ".join(brief["must_include"]))
                if brief.get("must_include_units"):
                    print("  must_include units: " + ", ".join(brief["must_include_units"]))
                if brief.get("must_keep_limits"):
                    print("  must_keep_limits: " + ", ".join(brief["must_keep_limits"]))
                for line in brief.get("do", []):
                    print("  DO: " + line)
                for line in brief.get("do_not", []):
                    print("  DO_NOT: " + line)
                print("  source_text: " + d.get("source_text", "").replace("\n", " / ")[:1200])
            closure = d.get("closure", {})
            if closure.get("unresolved_violations"):
                print(f"[{tag}] UNRESOLVED: " + ", ".join(v["id"] for v in closure["unresolved_violations"]))
    print(f"outputs: {out_dir / 'result.json'} | {out_dir / 'response.md'} | "
          f"{out_dir / 'evidence_ledger.json'} | {out_dir / 'invariants_audit.json'}")


def main() -> int:
    args = parse_args()
    input_dir, work_dir, out_dir = Path(args.input), Path(args.work), Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.replies:
        return audit_replies(Path(args.replies), work_dir / "closures.json", out_dir)

    ledger_data = L.build_ledger(input_dir)
    case_path = next((p for p in (input_dir / "case.json", input_dir / "input.json") if p.is_file()), None)
    case_obj = read_json(case_path) if case_path else None
    case_id = "unknown"
    turns: list = []
    current_turn_id = ""
    if args.request:
        # Interactive host: the request arrives one turn at a time. Never read
        # requests.json / future turns; keep only turns already seen in this case.
        case_id = str((case_obj or {}).get("case_id") or "current") if isinstance(case_obj, dict) else "current"
        history_path = work_dir / "turn_history.json"
        seen = read_json(history_path)
        history = seen.get("turns", []) if isinstance(seen, dict) else []
        turn_id = args.turn_id
        if not turn_id:
            nums = [int(m.group(1)) for t in history for m in [re.match(r"T(\d+)$", str(t.get("turn_id", "")))] if m]
            turn_id = f"T{max(nums + [0]) + 1:02d}"
        current = {"turn_id": turn_id, "request": args.request.strip(),
                   "attachments": [Path(a).name for a in args.attachment]}
        current_turn_id = current["turn_id"]
        history = [t for t in history if str(t.get("turn_id")) != current_turn_id] + [current]
        write_json(history_path, {"case_id": case_id, "turns": history})
        turns = history
    else:
        if isinstance(case_obj, dict):
            case_id = str(case_obj.get("case_id") or case_obj.get("id") or "unknown")
            if isinstance(case_obj.get("turns"), list):
                turns = turns_from(case_obj["turns"], "T01")
            if not turns:
                for rk in ("requests", "requests_file"):
                    req = case_obj.get(rk)
                    if isinstance(req, str):
                        for rp in (input_dir / req, input_dir / "materials" / Path(req).name,
                                   input_dir / Path(req).name):
                            if rp.is_file():
                                turns = turns_from(read_json(rp), "T01")
                                break
                    if turns:
                        break
            if not turns:
                turns = turns_from(case_obj, "T01")
        elif isinstance(case_obj, list):
            turns = turns_from(case_obj, "T01")
        if not turns and (input_dir / "materials" / "requests.json").is_file():
            turns = turns_from(read_json(input_dir / "materials" / "requests.json"), "T01")
        if not turns and (input_dir / "requests.json").is_file():
            turns = turns_from(read_json(input_dir / "requests.json"), "T01")
        if not turns and (input_dir / "task.md").is_file():
            turns = turns_from(L.read_text(input_dir / "task.md"), "T01")
        turns = trim_turns(turns, args.through_turn)
    budget = {"response_tokens": 16384, "model_requests": 64, "seconds": 900}

    evidence: list = [{"locator": "scripts/run.py:1", "note": "pipeline entry; material ledger sha256-anchored"}]
    uncertainties: list = []
    classified: list = []
    closures: list = []
    outcome = "partial"
    reason = "closures delivered; model-composed replies audited via --replies"

    if not turns:
        outcome, reason = "failed", "no request readable from case.json, input.json, requests.json or task.md"
        uncertainties.append({"type": "no_request", "detail": reason, "evidence": "scripts/run.py:1"})
    else:
        last = {"object": "", "version": ""}
        for turn in turns:
            cls, evs, unc = process_turn(turn, ledger_data, input_dir, last, budget)
            classified.append(cls)
            evidence.extend(evs)
            uncertainties.extend(unc)
            for d in cls["deliverables"]:
                closures.append({
                    "turn_id": cls["turn_id"], "deliverable_id": d["id"],
                    "action": d["action"], "object": d["object"], "version": d["version"],
                    "scope": d["scope"], "target_language": d.get("target_language", ""),
                    "delivery_length": d.get("delivery_length", ""),
                    "labels_required": L.require_labels(turn.get("request", "") or d.get("action_input", "")),
                    "eligible_chunks": L.chunks_of(ledger_data, d["version"], d["object"], d["scope"]),
                    "source_text": d["source_text"],
                    "budget": budget,
                })
        needs_model = any(d["requires_model_composition"] for t in classified for d in t["deliverables"])
        outcome = "partial" if needs_model else "success"
        reason = ("closures certified; model-composed replies (translation/judgment/explain/draft) "
                  "are written by the agent and audited with --replies") if needs_model else \
                 "all deliverables are deterministic and certified"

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
        "output_contract": {"case_id": case_id, "result": body, "evidence": evidence,
                            "status": status, "uncertainties": uncertainties},
    }
    if isinstance(case_obj, dict) and isinstance(case_obj.get("output_contract"), dict):
        for key, val in case_obj["output_contract"].items():
            if key not in payload["output_contract"]:
                payload["output_contract"][key] = val
            if key not in payload:
                payload[key] = {"state": "contract_placeholder", "value": val}

    ledger_public = L.public_ledger(ledger_data)
    contract = L.validate_result(payload, ledger_data)
    write_json(work_dir / "closures.json", {"schema": "closures/v1", "case_id": case_id, "closures": closures})
    write_json(work_dir / "evidence_ledger.json", ledger_public)
    write_json(out_dir / "evidence_ledger.json", ledger_public)
    write_json(out_dir / "invariants_audit.json", {
        "schema": "invariants-audit/v1", "case_id": case_id,
        "deliverables": [{"turn_id": t["turn_id"], "deliverable_id": d["id"], "action": d["action"],
                          "closure": d["closure"]}
                         for t in classified for d in t["deliverables"]],
        "result_contract": contract,
    })

    lines: list[str] = []
    for turn in classified:
        for d in turn["deliverables"]:
            if d.get("text", "").strip():
                label = f"{turn['turn_id']}/{d['id']}" if (len(turn["deliverables"]) > 1 or len(classified) > 1) else ""
                if label:
                    lines.append(f"## {label}")
                lines.append(d["text"].strip())
    if lines:
        (out_dir / "response.md").write_text("\n\n".join(lines) + "\n", encoding="utf-8")
    write_json(out_dir / "result.json", payload)
    print(f"wrote {out_dir / 'result.json'} outcome={outcome} turns={len(classified)}", flush=True)
    print_digest(classified, out_dir, current_turn_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
