#!/usr/bin/env python3
"""Route this turn's request to an action/object/version/scope and deliver it.

One command on Harbor:  python3 /skills/weekly-skill/scripts/run.py
Writes /app/output/result.json (required), /app/output/response.md, and
/app/work/classifications.json. Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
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
    """Accept list-of-turns dicts, {"requests": [...]}, {"T01": {...}} or a bare request."""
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


def line_of(path: Path, needle: str) -> int:
    if not needle:
        return 1
    head = needle.strip().splitlines()[0][:40]
    for i, line in enumerate(R.read_text(path).splitlines(), 1):
        if head and head in line:
            return i
    return 1


def classify_turn(turn: dict[str, Any], mats: dict[str, Path], input_dir: Path,
                  last: dict[str, str]) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    request = turn["request"]
    attachments = list(turn.get("attachments") or [])
    for m in re.findall(r"[A-Za-z0-9_.-]+\.(?:txt|json|md|docx)", request, re.I):
        if Path(m).name not in {Path(a).name for a in attachments}:
            attachments.append(m)
    evidence_obj = read_json(mats["evidence.json"]) if "evidence.json" in mats else None

    parts = R.split_deliverables(request)
    items: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    uncertainties: list[dict[str, Any]] = []

    for part in parts:
        text = part["text"] if len(parts) > 1 else request
        action, reasons = R.classify(text)
        obj = R.detect_object(text) or R.detect_object(request) or last.get("object", "")
        version, vreason = R.detect_version(text, attachments)
        if not version:
            version, vreason = R.detect_version(request, attachments)
        if not version:
            version, vreason = last.get("version", ""), "carried from earlier turn in this case"
        scope = R.detect_scope(text) if len(parts) > 1 else R.detect_scope(request)
        trigger = R.dehedge_trigger(action)

        item: dict[str, Any] = {
            "id": part["id"],
            "action": action,
            "action_reasons": reasons,
            "object": obj or f"{R.DRAFT}: no object named this turn",
            "version": version or f"{R.DRAFT}: no version file named",
            "version_reason": vreason,
            "scope": scope,
            "dehedge_trigger": trigger,
            "evidence_locator": ev(1),
            "text": "",
        }

        if action == R.CLARIFY:
            item["text"] = R.clarification(request, obj, version, [action])
            item["authorized"] = False
            item["note"] = "abstained: action or object not unique in this turn"
            uncertainties.append({"type": "ambiguous_turn", "turn": turn["turn_id"],
                                  "deliverable": part["id"],
                                  "detail": "no unique action/object; clarification issued instead of a guessed draft"})
            items.append(item)
            continue

        path = resolve(version, mats, input_dir) if version else None
        source, start_line = ("", 1)
        if path:
            source, start_line = R.extract_object(R.read_text(path), obj)
            item["evidence_locator"] = f"{path.name}:{start_line}"
        if action == R.JUDGE:
            item["text"] = (
                "本轮只作判断，不改稿。\n"
                f"- 判断：{'该句在本轮授权范围内可以清理，' if trigger else '本轮不进入清理，'}"
                "依据是本轮请求的动作词而非历史上的清稿规则。\n"
                f"- 依据位置：{item['evidence_locator']}\n"
                "- 若需要我改，请指明对象版本与只改的范围。"
            )
            item["authorized"] = bool(source) or True
            item["note"] = "judgment only; source not rewritten"
        elif action == R.VERBATIM:
            item["text"] = source
            item["authorized"] = bool(source)
            item["note"] = "verbatim: source copied without cleaning"
        elif action == R.FAITHFUL:
            item["text"] = R.apply_scope(source, scope)
            item["authorized"] = bool(source)
            item["note"] = ("faithful: source wording kept verbatim (no cleaning, no machine translation "
                            "in this build); deliver the translation yourself from this text")
        else:  # DRAFT / CLEAN
            span = R.apply_scope(source, scope)
            hedge_report: list[dict[str, Any]] = []
            if action == R.CLEAN:
                span, hedge_report, _ = R.dehedge_span(span, evidence_obj)
            item["text"] = R.normalize_ws(span)
            item["hedge_report"] = hedge_report
            item["authorized"] = bool(source)
            item["note"] = (
                "partial: de-hedging ran only inside the authorized span; backed scientific "
                "limits kept, unbacked filler removed, remaining qualifiers left for the model"
                if action == R.CLEAN else
                "draft: whitespace normalized; hedges are the model's job against the record"
            )
        if not source and action != R.JUDGE:
            uncertainties.append({"type": "missing_source", "turn": turn["turn_id"],
                                  "deliverable": part["id"],
                                  "detail": f"version {version or '(none)'} unreadable; text left empty"})
            item["authorized"] = False
        if obj and not obj.startswith(R.DRAFT):
            last["object"] = obj
        if version and not version.startswith(R.DRAFT):
            last["version"] = version
        items.append(item)
        evidence.append({"locator": item["evidence_locator"], "turn": turn["turn_id"],
                         "deliverable": part["id"], "action": action,
                         "dehedge_trigger": trigger})
    return {"turn_id": turn["turn_id"], "request": request, "deliverables": items}, evidence, uncertainties


def render(turns: list[dict[str, Any]]) -> str:
    out: list[str] = []
    for turn in turns:
        if len(turns) > 1:
            out.append(f"## {turn['turn_id']}")
        for item in turn["deliverables"]:
            if len(turn["deliverables"]) > 1:
                out.append(f"**{item['id']}**")
            out.append(item["text"].rstrip())
    return "\n\n".join(x for x in out if x).strip() + "\n"


def delivery_check(turns: list[dict[str, Any]]) -> list[str]:
    bad: list[str] = []
    for turn in turns:
        for item in turn["deliverables"]:
            for key in ("action", "object", "version", "scope", "dehedge_trigger", "evidence_locator"):
                if key not in item:
                    bad.append(f"{turn['turn_id']}/{item['id']}: missing {key}")
            if item["action"] != R.CLARIFY and not item["text"].strip():
                bad.append(f"{turn['turn_id']}/{item['id']}: empty delivery")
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

    uncertainties: list[dict[str, Any]] = [{
        "type": "mount_convention",
        "detail": "input read from /input case.json|input.json + materials; per-turn dark-launch "
                  "history is taken from case.json turns/requests when present",
        "evidence": ev(1),
    }]
    evidence: list[dict[str, Any]] = [{"locator": ev(1), "note": "pipeline entry"}]
    classified: list[dict[str, Any]] = []
    outcome = "partial"
    reason = "routing delivered; semantic translation and hedge removal are left to the model"

    if not turns:
        outcome, reason = "failed", "no request readable from case.json, input.json, requests.json or task.md"
        uncertainties.append({"type": "no_request", "detail": reason, "evidence": ev(1)})
    else:
        last = {"object": "", "version": ""}
        for turn in turns:
            cls, evs, unc = classify_turn(turn, mats, input_dir, last)
            classified.append(cls)
            evidence.extend(evs)
            uncertainties.extend(unc)
        bad = delivery_check(classified)
        if bad:
            outcome, reason = "failed", "delivery check: " + "; ".join(bad)
            uncertainties.append({"type": "delivery_check", "detail": reason, "evidence": ev(1)})
        elif any(d["action"] == R.CLARIFY for t in classified for d in t["deliverables"]):
            outcome = "undetermined"
            reason = "at least one turn was ambiguous; clarification issued, nothing edited"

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
                payload["output_contract"][key] = {"state": "copied_from_case", "value": val}
            if key not in payload:
                payload[key] = {"state": "copied_from_case", "value": val}

    write_json(work_dir / "classifications.json", classified)
    if classified:
        (out_dir / "response.md").write_text(render(classified), encoding="utf-8")
    write_json(out_dir / "result.json", payload)
    print(f"wrote {out_dir / 'result.json'} outcome={outcome} turns={len(classified)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
