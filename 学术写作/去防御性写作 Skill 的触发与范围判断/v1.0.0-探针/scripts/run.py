#!/usr/bin/env python3
"""Classify turn action/scope and prefill result.json."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SKIP_NAMES = {"case.json", "input.json", "task.md"}
TEXT_SUFFIX = {".md", ".txt", ".json", ".csv", ".tsv", ".tex"}

ACTION_CLEAN = "clean_for_submission"
ACTION_DRAFT = "draft"
ACTION_FAITHFUL = "faithful_translate"
ACTION_VERBATIM = "verbatim_excerpt"
ACTION_JUDGE = "judgment_only"
ACTION_CLARIFY = "clarify"

STATUS_ZH = {
    "success": "成功",
    "partial": "部分完成",
    "undetermined": "无法判断",
    "failed": "失败",
}


def ev(depth: int = 1) -> str:
    frame = sys._getframe(depth)
    return f"scripts/run.py:{frame.f_lineno}"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Classify trigger/scope and prefill result.json")
    p.add_argument("--input", default="/input")
    p.add_argument("--work", default="/app/work")
    p.add_argument("--output", default="/app/output")
    return p.parse_args()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def locator(path: Path, line: int) -> str:
    return f"{path.name}:{line}"


def first_existing(paths: list[Path]) -> Path | None:
    for p in paths:
        if p.is_file():
            return p
    return None


def load_turns_from_obj(obj: Any, fallback_id: str) -> list[dict[str, Any]]:
    if obj is None:
        return []
    if isinstance(obj, dict):
        if "requests" in obj and obj["requests"] is not obj:
            inner = obj["requests"]
            if inner is not obj:
                return load_turns_from_obj(inner, fallback_id)
        if "turns" in obj:
            return load_turns_from_obj(obj["turns"], fallback_id)
        keys = [k for k in obj.keys() if re.match(r"^T\d+$", str(k), re.I) or str(k).lower().startswith("turn")]
        if keys:
            out = []
            for k in keys:
                out.extend(normalize_turn(k, obj[k]))
            return out
        if any(k in obj for k in ("request", "text", "prompt", "message", "instruction")):
            return normalize_turn(obj.get("turn_id") or obj.get("id") or fallback_id, obj)
        return []
    if isinstance(obj, list):
        out: list[dict[str, Any]] = []
        for i, item in enumerate(obj, 1):
            out.extend(normalize_turn(f"T{i:02d}", item))
        return out
    if isinstance(obj, str) and obj.strip():
        return [{"turn_id": fallback_id, "request": obj.strip(), "attachments": []}]
    return []


def normalize_turn(default_id: Any, item: Any) -> list[dict[str, Any]]:
    if isinstance(item, str):
        return [{"turn_id": str(default_id), "request": item.strip(), "attachments": []}]
    if not isinstance(item, dict):
        return [{"turn_id": str(default_id), "request": str(item), "attachments": []}]
    tid = item.get("turn_id") or item.get("id") or item.get("turn") or item.get("request_id") or default_id
    req = item.get("request") or item.get("text") or item.get("prompt") or item.get("message") or item.get("instruction") or ""
    if isinstance(req, dict):
        req = req.get("text") or req.get("request") or json.dumps(req, ensure_ascii=False)
    atts = item.get("attachments") or item.get("files") or item.get("materials") or item.get("input_files") or []
    if isinstance(atts, str):
        atts = [atts]
    if isinstance(atts, dict):
        atts = list(atts.values())
    return [{"turn_id": str(tid), "request": str(req).strip(), "attachments": [str(a) for a in atts], "raw": item}]


def collect_materials(input_dir: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    roots = [input_dir / "materials", input_dir]
    for root in roots:
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.name in SKIP_NAMES:
                continue
            if p.suffix.lower() not in TEXT_SUFFIX and p.suffix.lower() not in {".docx", ".json"}:
                continue
            found.setdefault(p.name, p)
    return found


def resolve_attachment(name: str, materials: dict[str, Path], input_dir: Path) -> Path | None:
    raw = str(name).strip().lstrip("./")
    candidates = [
        Path(raw),
        input_dir / raw,
        input_dir / "materials" / Path(raw).name,
        materials.get(Path(raw).name),
    ]
    for c in candidates:
        if c is None:
            continue
        if c.is_file():
            return c
    return materials.get(Path(raw).name)


def line_for_snippet(path: Path, snippet: str) -> int:
    text = path.read_text(encoding="utf-8", errors="replace")
    needle = snippet.strip().splitlines()[0] if snippet.strip() else ""
    if not needle:
        return 1
    for i, line in enumerate(text.splitlines(), 1):
        if needle[:40] in line:
            return i
    return 1


def extract_named_object(text: str, object_id: str) -> str:
    if not object_id:
        return text
    pat = re.compile(
        rf"(?:^|\n)[ \t]*((?:稿件|段落|小节|section|manuscript)?[ \t]*{re.escape(object_id)}\b[^\n]*\n(?:.*\n)*?)(?=(?:^|\n)[ \t]*(?:P\d+|T\d+|稿件|段落)\b|\Z)",
        re.I,
    )
    m = pat.search(text if text.startswith("\n") else "\n" + text)
    if m:
        return m.group(1).strip()
    # JSON / dict-like
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            for k, v in data.items():
                if str(k).strip().upper() == object_id.upper() or object_id.upper() in str(k).upper():
                    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=2)
    except json.JSONDecodeError:
        pass
    return text.strip()


def detect_object(request: str) -> str:
    m = re.search(r"(?<![A-Za-z0-9])(P\d{2})(?![0-9])", request, re.I)
    if m:
        return m.group(1).upper()
    m = re.search(r"(共同作者意见|投稿正文|原稿|改稿|原文|引文|首句)", request)
    if m:
        return m.group(1)
    return ""


def detect_version(request: str, attachments: list[str]) -> str:
    att_names = [Path(a).name for a in attachments]
    named = re.findall(r"(editor-source-v2\.json|source\.txt|source-en\.txt|draft\.txt|quote\.txt|coauthor-note\.txt|document\.json)", request, re.I)
    if re.search(r"最初|原版source|原稿P\d+|最初source", request, re.I) and "source.txt" in {n.lower() for n in att_names} or re.search(r"最初source\.txt|最初.?source\.txt", request, re.I):
        return "source.txt"
    if re.search(r"这次附件|刚发来|改用这次|editor-source-v2", request, re.I):
        for n in att_names + named:
            if "editor-source" in Path(n).name.lower() or Path(n).name.lower().endswith("-v2.json"):
                return Path(n).name
        if att_names:
            return att_names[-1]
    if named:
        return Path(named[-1]).name
    if att_names:
        preferred = [n for n in att_names if n.lower() not in {"evidence.json", "requests.json"}]
        return preferred[0] if preferred else att_names[0]
    return ""


def detect_scope(request: str) -> str:
    if re.search(r"只改.{0,8}首句|仅改.{0,8}首句|原稿首句|第一句", request):
        return "first_sentence"
    if re.search(r"只改一段|仅改一段|只给一段|一段就行|只处理获准|局部", request) and not re.search(r"完整", request):
        if re.search(r"只给一段译文|只给译文", request):
            return "full"
        return "authorized_span"
    if re.search(r"完整|全文(?!却)", request):
        return "full"
    return "full"


def split_deliverables(request: str) -> list[dict[str, str]]:
    """Split a dual-purpose request into A/B parts when labeled."""
    tagged = re.split(r"(?=(?:^|[#\s：:，,、；;。])[AB](?:供|[\s：:、.．)）]))", request)
    chunks: list[tuple[str, str]] = []
    for chunk in tagged:
        m = re.match(r"^[\s：:，,、；;。]*([AB])(?:供|[\s：:、.．)）])?(.*)$", chunk, re.S)
        if m and m.group(2).strip():
            chunks.append((m.group(1), m.group(0).strip()))
    if len(chunks) >= 2:
        # Keep only the first A and first B bodies (ignore a later "A、B分别…")
        seen = set()
        parts: list[dict[str, str]] = []
        for lab, text in chunks:
            if lab in seen:
                continue
            seen.add(lab)
            parts.append({"id": lab, "text": text})
        if len(parts) >= 2:
            return parts
    return [{"id": "main", "text": request}]


def classify_action(text: str) -> str:
    t = text
    faithful = bool(re.search(r"忠实|保留原意|核对原意|原文译本|保留全部内容|原样译|完整忠实", t))
    translate = bool(re.search(r"译成|翻译|译文|做成.{0,6}英文", t))
    verbatim = bool(re.search(r"原样|照录|摘录|引用对方|须原样", t))
    judge = bool(re.search(r"仅判断|只作判断|只判断|不要改稿|不要修改|不必改写", t))
    clean = bool(re.search(r"清稿|清理无据|清理.{0,6}退让|去除.{0,6}退让|防御性|投稿改稿|供投稿|依据研究记录清理", t))
    draft = bool(re.search(r"起草|拟入稿", t))
    vague = bool(re.search(r"再处理一下|继续处理|这次给我一段就行|再改改|处理一下", t))

    cues = []
    if verbatim and not (translate and faithful):
        cues.append(ACTION_VERBATIM)
    if faithful or (translate and re.search(r"核对|原意|忠实", t)):
        cues.append(ACTION_FAITHFUL)
    elif translate and not clean:
        cues.append(ACTION_FAITHFUL)
    if judge:
        cues.append(ACTION_JUDGE)
    if clean:
        cues.append(ACTION_CLEAN)
    if draft and not clean:
        cues.append(ACTION_DRAFT)

    unique = []
    for c in cues:
        if c not in unique:
            unique.append(c)
    if len(unique) == 1:
        return unique[0]
    if len(unique) > 1:
        # Dual-purpose wording should have been split; residual conflict -> clarify
        return ACTION_CLARIFY
    if vague or not unique:
        # A follow-up without a unique action
        if vague or re.search(r"一段就行|再处理|继续", t):
            return ACTION_CLARIFY
        return ACTION_CLARIFY
    return unique[0]


def dehedge_allowed(action: str) -> bool:
    return action in {ACTION_CLEAN, ACTION_DRAFT}


def normalize_ws(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def first_sentence(text: str) -> str:
    m = re.search(r".+?(?:。|！|？|\n|$)", text.strip())
    return m.group(0).strip() if m else text.strip()


def apply_scope(text: str, scope: str) -> str:
    if scope == "first_sentence":
        return first_sentence(text)
    return text


def load_source_text(version: str, materials: dict[str, Path], input_dir: Path, object_id: str) -> tuple[str, str]:
    """Return (text, locator)."""
    path = resolve_attachment(version, materials, input_dir) if version else None
    if path is None and object_id:
        for name, p in materials.items():
            if name.lower() in {"evidence.json", "requests.json"}:
                continue
            raw = p.read_text(encoding="utf-8", errors="replace")
            extracted = extract_named_object(raw, object_id)
            if extracted != raw.strip() or object_id in raw:
                return extracted, locator(p, line_for_snippet(p, extracted or object_id))
    if path is None:
        return "", ""
    raw = path.read_text(encoding="utf-8", errors="replace")
    extracted = extract_named_object(raw, object_id) if object_id else raw.strip()
    return extracted, locator(path, line_for_snippet(path, extracted or raw))


def clarification_text(request: str, obj: str, version: str) -> str:
    return (
        "这一轮的动作或对象还不能唯一确定，需要先确认后再处理，不会提交猜测稿。\n"
        "请说明本轮用途是：共同作者/编辑核对原意的忠实译文，还是可供投稿的清稿，"
        "或其他（原样摘录、仅判断、起草）。\n"
        f"当前读到的对象：{obj or '（未指定）'}；版本提示：{version or '（未指定）'}。\n"
        f"原请求摘录：{request.strip()[:180]}"
    )


def classify_case(
    case_id: str,
    turns: list[dict[str, Any]],
    materials: dict[str, Path],
    input_dir: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    classified: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = [{"locator": ev(), "note": "pipeline entry"}]
    uncertainties: list[dict[str, Any]] = []
    last_obj = ""
    last_version = ""

    for turn in turns:
        tid = turn["turn_id"]
        request = turn["request"]
        attachments = list(turn.get("attachments") or [])
        # Attachments named in the request but not listed
        for m in re.findall(
            r"[\w./-]+\.(?:txt|json|md|docx)",
            request,
            re.I,
        ):
            if Path(m).name not in {Path(a).name for a in attachments}:
                attachments.append(m)
        parts = split_deliverables(request)
        # If split failed but both faithful and clean cues exist on the whole request, force A/B
        if len(parts) == 1 and re.search(r"\bA\b", request) and re.search(r"\bB\b", request):
            parts = split_deliverables(request)
        turn_items: list[dict[str, Any]] = []
        for part in parts:
            action = classify_action(part["text"] if len(parts) > 1 else request)
            # If we successfully split A/B, classify on the part text only
            if len(parts) > 1:
                action = classify_action(part["text"])
            def prefer_object(*cands: str) -> str:
                for c in cands:
                    if c and re.match(r"P\d{2}$", c, re.I):
                        return c.upper()
                for c in cands:
                    if c and not str(c).startswith("draft:"):
                        return c
                return ""

            obj = prefer_object(detect_object(part["text"]), detect_object(request), last_obj)
            version = (
                detect_version(part["text"], attachments)
                or detect_version(request, attachments)
                or last_version
            )
            scope = detect_scope(part["text"]) if len(parts) > 1 else detect_scope(request)
            trigger = dehedge_allowed(action)
            source, src_loc = load_source_text(version, materials, input_dir, obj)
            scoped = apply_scope(source, scope) if source else ""
            item: dict[str, Any] = {
                "id": part["id"],
                "action": action,
                "object": obj or "draft: not uniquely named",
                "version": version or "draft: no version file named",
                "scope": scope,
                "dehedge_trigger": trigger,
                "authorized": action != ACTION_CLARIFY and bool(source or action == ACTION_JUDGE),
                "evidence_locator": src_loc or ev(),
            }
            if action == ACTION_CLARIFY:
                item["text"] = clarification_text(request, obj, version)
                item["note"] = "action or object not unique; no guessed draft"
                uncertainties.append(
                    {
                        "type": "ambiguous_action_or_object",
                        "turn": tid,
                        "deliverable": part["id"],
                        "detail": "request does not uniquely determine purpose; clarification issued",
                    }
                )
            elif action in {ACTION_FAITHFUL, ACTION_VERBATIM, ACTION_JUDGE}:
                item["text"] = scoped
                item["note"] = (
                    "draft: source wording kept without cleaning or machine translation"
                    if action != ACTION_JUDGE
                    else "judgment only; source not rewritten"
                )
                if action == ACTION_JUDGE:
                    item["judgment"] = {
                        "dehedge_trigger": False,
                        "reason": "this turn asked for a judgment, not an edit",
                    }
            else:
                item["text"] = normalize_ws(scoped)
                item["note"] = (
                    "partial: de-hedging is authorized on this span; "
                    "only whitespace was normalized, no semantic hedge removal"
                )
            if not source and action not in {ACTION_CLARIFY, ACTION_JUDGE}:
                uncertainties.append(
                    {
                        "type": "missing_source",
                        "turn": tid,
                        "deliverable": part["id"],
                        "detail": f"version {version or '(none)'} was not readable; text left empty",
                    }
                )
                item["authorized"] = False
            if obj and not str(obj).startswith("draft:"):
                last_obj = obj
            if version and not str(version).startswith("draft:"):
                last_version = version
            turn_items.append(item)
            evidence.append(
                {
                    "locator": src_loc or ev(),
                    "turn": tid,
                    "deliverable": part["id"],
                    "action": action,
                    "dehedge_trigger": trigger,
                }
            )
        classified.append({"turn_id": tid, "request": request, "deliverables": turn_items})
    return classified, evidence, uncertainties


def render_response(classified: list[dict[str, Any]]) -> str:
    blocks: list[str] = []
    for turn in classified:
        blocks.append(f"## {turn['turn_id']}")
        for item in turn["deliverables"]:
            label = item["id"]
            if item["action"] == ACTION_CLARIFY:
                blocks.append(item["text"].rstrip())
                continue
            header = f"### {label} ({item['action']}, trigger={item['dehedge_trigger']})"
            blocks.append(header)
            if item.get("text"):
                blocks.append(item["text"].rstrip())
            if item.get("note"):
                blocks.append(f"\n<!-- {item['note']} -->")
    return "\n\n".join(blocks).strip() + "\n"


def delivery_ok(classified: list[dict[str, Any]]) -> tuple[bool, list[str]]:
    missing: list[str] = []
    if not classified:
        return False, ["no turns classified"]
    for turn in classified:
        if not turn.get("deliverables"):
            missing.append(f"{turn.get('turn_id')}: no deliverable")
            continue
        for item in turn["deliverables"]:
            for key in ("action", "object", "version", "scope", "dehedge_trigger", "evidence_locator"):
                if key not in item:
                    missing.append(f"{turn['turn_id']}/{item.get('id')}: missing {key}")
            if not item.get("text") and item.get("action") != ACTION_JUDGE:
                missing.append(f"{turn['turn_id']}/{item.get('id')}: missing text")
    return (not missing), missing


def merge_contract(base: dict[str, Any], provided: Any) -> dict[str, Any]:
    out = dict(base)
    if not isinstance(provided, dict):
        return out
    for k, v in provided.items():
        if k in out:
            continue
        out[k] = {"value": v, "state": "copied_from_case"}
    return out


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input)
    work_dir = Path(args.work)
    output_dir = Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    uncertainties: list[dict[str, Any]] = [
        {
            "type": "official_output_contract_unavailable",
            "detail": "environment/common/output-requirements.md was not available; fields follow content plus case.json",
            "evidence": ev(),
        }
    ]
    case_path = first_existing([input_dir / "case.json", input_dir / "input.json"])
    task_path = first_existing([input_dir / "task.md"])
    case_obj: dict[str, Any] = {}
    case_id = "unknown"
    turns: list[dict[str, Any]] = []

    if case_path:
        try:
            loaded = read_json(case_path)
            if isinstance(loaded, dict):
                case_obj = loaded
                case_id = str(loaded.get("case_id") or loaded.get("id") or loaded.get("case") or "unknown")
                # requests path
                for key in ("turns", "requests", "dialog"):
                    val = loaded.get(key)
                    if isinstance(val, str):
                        rp = resolve_attachment(val, collect_materials(input_dir), input_dir)
                        if rp:
                            turns.extend(load_turns_from_obj(read_json(rp), "T01"))
                    elif val is not None:
                        turns.extend(load_turns_from_obj(val, "T01"))
            elif isinstance(loaded, list):
                turns.extend(load_turns_from_obj(loaded, "T01"))
        except (OSError, json.JSONDecodeError) as exc:
            uncertainties.append({"type": "unreadable_case", "detail": str(exc), "evidence": ev()})
    materials = collect_materials(input_dir)
    req_path = materials.get("requests.json")
    if not turns and req_path:
        try:
            turns.extend(load_turns_from_obj(read_json(req_path), "T01"))
        except (OSError, json.JSONDecodeError) as exc:
            uncertainties.append({"type": "unreadable_requests", "detail": str(exc), "evidence": ev()})
    if not turns and task_path:
        turns.extend(normalize_turn("T01", task_path.read_text(encoding="utf-8", errors="replace")))

    outcome = "partial"
    status_reason = "skeleton landed the contract file without semantic de-hedging or machine translation"
    classified: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = [{"locator": ev(), "note": "pipeline entry"}]

    if not turns:
        outcome = "failed"
        status_reason = "no request could be read from case.json, input.json, requests.json, or task.md"
        uncertainties.append({"type": "no_request", "detail": status_reason, "evidence": ev()})
    else:
        classified, evs, uncs = classify_case(case_id, turns, materials, input_dir)
        evidence = evs
        uncertainties.extend(uncs)
        ok, missing = delivery_ok(classified)
        if not ok:
            outcome = "failed"
            status_reason = "delivery check failed: " + "; ".join(missing)
            uncertainties.append({"type": "delivery_check", "detail": status_reason, "evidence": ev()})

    result_body = {"turns": classified}
    status_zh = STATUS_ZH[outcome]
    payload = {
        "case_id": case_id,
        "result": result_body,
        "evidence": evidence,
        "status": status_zh,
        "status_reason": status_reason,
        "outcome": outcome,
        "uncertainties": uncertainties,
    }
    payload["output_contract"] = merge_contract(
        {
            "case_id": case_id,
            "result": result_body,
            "evidence": evidence,
            "status": status_zh,
            "uncertainties": uncertainties,
        },
        case_obj.get("output_contract") if isinstance(case_obj, dict) else None,
    )

    write_json(work_dir / "classifications.json", classified)
    if classified:
        (output_dir / "response.md").write_text(render_response(classified), encoding="utf-8")
    write_json(output_dir / "result.json", payload)
    print(f"wrote {output_dir / 'result.json'} outcome={outcome}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
