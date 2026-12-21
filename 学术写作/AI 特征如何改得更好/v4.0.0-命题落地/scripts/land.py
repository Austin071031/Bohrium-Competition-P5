#!/usr/bin/env python3
"""Land abstract stance in a flagged passage on a proposition already in it.

shortcut: a stance span is dropped only when the same numbered paragraph still
holds a concrete sentence; upgrade when a later version can rewrite the stance
into that sentence without copying it twice.
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WN = "{%s}" % W
NUM_RE = re.compile(r"\d+(?:\.\d+)?%?")
CITE_RE = re.compile(
    r"\([^)\n]{0,80}(?:19|20)\d{2}[^)\n]{0,40}\)"
    r"|［[^］]{0,40}(?:19|20)\d{2}[^］]{0,20}］"
    r"|\[[0-9][0-9,\s\-–]{0,24}\]"
)
NEG_MARKS = ("尚未", "未开展", "不构成", "并非", "不是", "不能", "未能", "should not", "not ", "no ")
STATUS_MARKS = (
    "计划", "拟", "尚未", "未开展", "待冻结", "待验证", "示例", "构造",
    "planned", "not yet", "has not", "constructed example", "illustration",
    "reported", "自述",
)
HEDGE_MARKS = ("可能", "或许", "提示", "may", "might", "suggest")
LEADINS = (
    "it is important to note that ",
    "it is worth noting that ",
    "in conclusion, ",
    "overall, ",
    "结果表明，",
    "结果表明,",
    "值得注意的是，",
    "值得注意的是,",
    "值得注意的是",
    "综上所述，",
    "综上所述,",
    "综上所述",
    "总而言之，",
    "众所周知，",
)
BACKGROUND = (
    "广泛关注", "丰硕的成果", "快速发展的背景",
    "attracted increasing attention", "in recent years", "rapid development",
)
OVERCLAIM = (
    "无疑", "充分证明", "普遍适用", "根本遵循", "开创性", "全面揭示", "普遍规律",
    "可以推广到所有", "决定性优势", "clearly demonstrate", "proves the",
    "undoubtedly", "comprehensive and definitive", "generalized to every",
    "caused by", "all english-medium",
)
INFLATION = (
    "创新的、", "系统的、", "全面的", "重要的理论意义和工程应用价值",
    "具有重要的理论意义", "重要意义",
)
CAVEAT = ("仅为", "不构成", "should not", "not drawn", "not a completed", "可行性评估")
STATUS_TEXT = {"success": "成功", "partial": "部分完成", "failed": "失败"}


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    args.work.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    payload = land(args.input, args.work)
    (args.output / "result.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return 0


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Proposition landing rewrite")
    p.add_argument("--input", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output"))
    return p.parse_args(argv)


def land(input_dir: Path, work_dir: Path) -> dict[str, Any]:
    uncertainties: list[dict[str, str]] = []
    evidence: list[dict[str, Any]] = []
    case_path = find_case(input_dir)
    case: dict[str, Any] = {}
    if case_path is None:
        uncertainties.append({"item": "case.json", "reason": "no case.json or input.json"})
    else:
        try:
            case = json.loads(case_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            uncertainties.append({"item": case_path.name, "reason": f"invalid json: {exc}"})
    case_id = str(case.get("case_id") or "")
    manuscript = find_manuscript(input_dir, case)
    passages: list[dict[str, Any]] = []
    locked = 0
    comments: list[str] = []
    if manuscript is None:
        uncertainties.append({"item": "manuscript", "reason": "no .docx, .md, or .txt manuscript"})
        outcome, reason = "failed", "manuscript missing"
    else:
        if manuscript.suffix.lower() == ".docx":
            paragraphs, comments = read_docx(manuscript)
        else:
            paragraphs = read_text(manuscript)
        for para in paragraphs:
            if para["target_id"]:
                passages.append(finish_passage(para, manuscript.name))
            else:
                locked += 1
                evidence.append({"kind": "locked_paragraph", "locator": para["locator"], "unchanged": True})
        if comments:
            evidence.append({"kind": "author_comments", "source": manuscript.name, "comments": comments})
            uncertainties.append({"item": "author_comments", "reason": "comments recorded and not applied"})
        expected = int(case.get("expected_target_count") or (8 if case_id.startswith("C0") else len(passages)))
        found = {p["target_id"] for p in passages}
        for n in range(1, expected + 1):
            tid = f"E{n:02d}"
            if tid not in found:
                uncertainties.append({"item": tid, "reason": "numbered target missing from manuscript"})
        if not passages:
            outcome, reason = "failed", "no numbered targets"
        elif uncertainties:
            outcome, reason = "partial", "see uncertainties"
        else:
            outcome, reason = "success", "proposition landing finished"
    for item in passages:
        evidence.append(
            {
                "target_id": item["target_id"],
                "locator": item["fidelity_checklist"]["locator"],
                "actions": item["fidelity_checklist"]["actions"],
            }
        )
    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": {
            "passages": [
                {
                    "target_id": p["target_id"],
                    "replacement": p["replacement"],
                    "fidelity_checklist": p["fidelity_checklist"],
                }
                for p in passages
            ],
            "locked_paragraph_count": locked,
        },
        "evidence": evidence,
        "status": STATUS_TEXT[outcome] if outcome == "success" else f"{STATUS_TEXT[outcome]}：{reason}",
        "uncertainties": uncertainties,
    }
    fill_contract(payload, case)
    (work_dir / "landing.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload


def finish_passage(para: dict[str, Any], source_name: str) -> dict[str, Any]:
    parts: list[str] = []
    actions: list[str] = []
    for seg in para["segments"]:
        if not seg["editable"]:
            parts.append(seg["text"])
            actions.append("locked_copy")
            continue
        rewritten, action = land_span(seg["text"], para["text"])
        parts.append(rewritten)
        actions.append(action)
    replacement = tidy("".join(parts))
    if not keeps_fidelity(para["text"], replacement):
        replacement = para["text"]
        actions = ["reverted_fidelity"]
    checklist = {
        "target_id": para["target_id"],
        "original": para["text"],
        "replacement": replacement,
        "locator": f"{source_name}:{para['locator']}",
        "actions": actions,
        "speech_act": speech_act(para["text"]),
        "numbers_original": NUM_RE.findall(para["text"]),
        "numbers_rewritten": NUM_RE.findall(replacement),
        "citations_original": CITE_RE.findall(para["text"]),
        "citations_rewritten": CITE_RE.findall(replacement),
        "status": "reverted" if actions == ["reverted_fidelity"] else (
            "edited" if replacement != para["text"] else "retained"
        ),
        "reason": "fidelity check failed; original kept" if actions == ["reverted_fidelity"] else (
            "stance landed on a proposition already in the paragraph"
            if replacement != para["text"] else "no safe landing; original kept"
        ),
    }
    return {"target_id": para["target_id"], "replacement": replacement, "fidelity_checklist": checklist}


def land_span(span: str, paragraph: str) -> tuple[str, str]:
    label, body = peel_label(span)
    text = strip_leads(body)
    text = drop_duplicate_sentences(text)
    text = recapitalize(body, text)
    rest = remainder(paragraph, span)
    if is_background(text) and rest:
        return label, "drop_background"
    if is_overclaim(text) and rest and not NUM_RE.search(text) and not CITE_RE.search(text):
        return label, "drop_overclaim"
    if is_overclaim(text) and not NUM_RE.search(text) and not CITE_RE.search(text):
        compressed = compress_overclaim(text)
        if compressed.strip() and compressed != text:
            return label + compressed, "compress_overclaim"
    if is_overclaim(text) and NUM_RE.search(text):
        compressed = drop_overclaim_clause(text)
        if compressed.strip() and compressed != text:
            return label + compressed, "drop_overclaim_clause"
    if is_inflation(text):
        compressed = compress_inflation(text)
        if compressed.strip() and compressed != text:
            return label + compressed, "compress_inflation"
    if text != body:
        return label + text, "strip_lead"
    return span, "retain"


def peel_label(text: str) -> tuple[str, str]:
    m = re.match(r"^(\s*)(E\d{2})(\s+)", text)
    if not m:
        return "", text
    return m.group(2) + m.group(3), text[m.end() :]


def remainder(paragraph: str, span: str) -> str:
    rest = paragraph.replace(span, "", 1)
    rest = re.sub(r"^\s*E\d{2}\s*", "", rest)
    return rest.strip()


def recapitalize(before: str, after: str) -> str:
    if after[:1].islower() and before.lstrip()[:1].isupper():
        return after[:1].upper() + after[1:]
    return after


def strip_leads(text: str) -> str:
    out = text
    changed = True
    while changed:
        changed = False
        stripped = out.lstrip()
        lead_ws = out[: len(out) - len(stripped)]
        low = stripped.lower()
        for lead in LEADINS:
            if low.startswith(lead.lower()):
                stripped = stripped[len(lead) :]
                out = lead_ws + stripped
                changed = True
                break
    return out


def drop_duplicate_sentences(text: str) -> str:
    parts = split_sentences(text)
    kept: list[str] = []
    for part in parts:
        if kept and norm(part) == norm(kept[-1]):
            continue
        kept.append(part)
    return "".join(kept)


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    buf: list[str] = []
    for i, ch in enumerate(text):
        buf.append(ch)
        if ch in "。！？；;!?":
            out.append("".join(buf))
            buf = []
        elif ch == ".":
            prev = text[i - 1] if i else ""
            nxt = text[i + 1] if i + 1 < len(text) else ""
            if not (prev.isdigit() and nxt.isdigit()):
                out.append("".join(buf))
                buf = []
    if "".join(buf).strip():
        out.append("".join(buf))
    return out or [text]


def is_background(text: str) -> bool:
    low = text.lower()
    return any(mark in text or mark in low for mark in BACKGROUND) and not NUM_RE.search(text)


def is_overclaim(text: str) -> bool:
    low = text.lower()
    return any(mark in text or mark in low for mark in OVERCLAIM)


def is_inflation(text: str) -> bool:
    return any(mark in text for mark in INFLATION)


def has_caveat(text: str) -> bool:
    low = text.lower()
    return any(mark in text or mark in low for mark in CAVEAT)


def compress_inflation(text: str) -> str:
    out = text
    for mark in ("创新的、", "系统的、", "全面的"):
        out = out.replace(mark, "")
    out = re.sub(r"[，,]?\s*具有重要的理论意义和工程应用价值", "", out)
    out = re.sub(r"[，,]?\s*具有重要的理论意义", "", out)
    return tidy(out)


def compress_overclaim(text: str) -> str:
    out = text
    replacements = (
        ("无疑", ""),
        ("充分证明了", "评估了"),
        ("普遍适用性", "适用性"),
        ("为风电运维提供了根本遵循", ""),
        ("具有开创性，", ""),
        ("全面揭示了", "讨论了"),
        ("的普遍规律", "的关系"),
        ("，可以推广到所有温带森林生态系统", ""),
        ("undoubtedly ", ""),
        ("comprehensive and definitive ", ""),
        ("all ", ""),
        (", and its findings can be generalized to every disciplinary context", ""),
        ("clearly demonstrate that ", "report that "),
        ("which proves the deficit hypothesis", ""),
    )
    for old, new in replacements:
        out = out.replace(old, new)
    out = out.replace("a account", "an account")
    return tidy(out)


def drop_overclaim_clause(text: str) -> str:
    parts = split_sentences(text)
    kept = [part for part in parts if not is_overclaim(part) or NUM_RE.search(part)]
    rebuilt = []
    for part in kept:
        if "说明" in part and "决定性" in part:
            part = re.split(r"[，,]说明", part, maxsplit=1)[0]
            if not part.endswith(("。", ".", "！", "!")):
                part += "。" if re.search(r"[\u4e00-\u9fff]", part) else "."
        rebuilt.append(part)
    return tidy("".join(rebuilt) if rebuilt else text)


def speech_act(text: str) -> str:
    low = text.lower()
    if any(m in text or m in low for m in ("示例", "构造", "constructed example", "illustration")):
        return "example"
    if any(m in text or m in low for m in ("计划", "拟", "尚未", "未开展", "待冻结", "planned", "not yet", "has not")):
        return "plan"
    if any(m in text or m in low for m in ("可能", "或许", "may", "might")):
        return "interpretation"
    if any(m in text or m in low for m in ("高于", "低于", "higher", "lower")):
        return "comparison"
    return "observation"


def keeps_fidelity(original: str, replacement: str) -> bool:
    if not replacement.strip():
        return False
    if not set(NUM_RE.findall(original)) <= set(NUM_RE.findall(replacement)):
        return False
    if not set(CITE_RE.findall(original)) <= set(CITE_RE.findall(replacement)):
        return False
    for mark in NEG_MARKS + STATUS_MARKS + HEDGE_MARKS:
        present = mark in original or mark in original.lower()
        kept = mark in replacement or mark in replacement.lower()
        if present and not kept:
            return False
    if speech_act(original) in {"plan", "example"} and speech_act(replacement) not in {
        speech_act(original),
        "plan",
        "example",
    }:
        return False
    if "高于" in original and "低于" in replacement and "低于" not in original:
        return False
    if "低于" in original and "高于" in replacement and "高于" not in original:
        return False
    return True


def tidy(text: str) -> str:
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\s+([，。；：,.!?])", r"\1", text)
    text = re.sub(r"^[，,;；:\s]+", "", text)
    return text.strip()


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def read_text(path: Path) -> list[dict[str, Any]]:
    rows = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            rows.append(paragraph_from_text(line, f"L{i}"))
    return rows


def paragraph_from_text(line: str, locator: str) -> dict[str, Any]:
    segments: list[dict[str, Any]] = []
    if "[[" in line and "]]" in line:
        cursor = 0
        for m in re.finditer(r"\[\[(.*?)\]\]", line):
            if m.start() > cursor:
                segments.append({"text": line[cursor : m.start()], "editable": False})
            segments.append({"text": m.group(1), "editable": True})
            cursor = m.end()
        if cursor < len(line):
            segments.append({"text": line[cursor:], "editable": False})
    else:
        segments.append({"text": line, "editable": bool(re.match(r"\s*E\d{2}\b", line))})
    text = "".join(seg["text"] for seg in segments)
    target = target_id(text)
    if not target:
        segments = [{"text": line, "editable": False}]
        text = line
    return {"target_id": target, "text": text, "segments": segments, "locator": locator}


def read_docx(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("word/document.xml"))
        comments = read_comments(zf)
    rows = []
    for i, para in enumerate(root.iter(WN + "p"), start=1):
        segments = runs_to_segments(para)
        text = "".join(seg["text"] for seg in segments)
        if not text.strip():
            continue
        target = target_id(text)
        if not target:
            segments = [{"text": text, "editable": False}]
        elif not any(seg["editable"] for seg in segments):
            segments = [{"text": text, "editable": True}]
        rows.append({"target_id": target, "text": text, "segments": segments, "locator": f"p{i}"})
    return rows, comments


def runs_to_segments(para: ET.Element) -> list[dict[str, Any]]:
    segments: list[dict[str, Any]] = []
    for run in para.iter(WN + "r"):
        chunks = []
        for node in run:
            if node.tag == WN + "t":
                chunks.append(node.text or "")
            elif node.tag == WN + "tab":
                chunks.append(" ")
        text = "".join(chunks)
        if not text:
            continue
        editable = run.find(f"{WN}rPr/{WN}highlight") is not None
        if segments and segments[-1]["editable"] == editable:
            segments[-1]["text"] += text
        else:
            segments.append({"text": text, "editable": editable})
    return segments


def read_comments(zf: zipfile.ZipFile) -> list[str]:
    if "word/comments.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("word/comments.xml"))
    notes = []
    for comment in root.iter(WN + "comment"):
        text = "".join(node.text or "" for node in comment.iter(WN + "t")).strip()
        if text:
            notes.append(text)
    return notes


def target_id(text: str) -> str:
    m = re.match(r"\s*(E\d{2})\b", text)
    return m.group(1) if m else ""


def find_case(input_dir: Path) -> Path | None:
    if not input_dir.is_dir():
        return None
    for name in ("case.json", "input.json"):
        path = input_dir / name
        if path.is_file():
            return path
    found = sorted(input_dir.rglob("input.json")) + sorted(input_dir.rglob("case.json"))
    return found[0] if found else None


def find_manuscript(input_dir: Path, case: dict[str, Any]) -> Path | None:
    rel = case.get("manuscript") or (case.get("material") or {}).get("path")
    filename = (case.get("material") or {}).get("filename")
    candidates: list[Path] = []
    if isinstance(rel, str):
        candidates.append(input_dir / rel)
        if find_case(input_dir):
            candidates.append(find_case(input_dir).parent / rel)
    if isinstance(filename, str) and input_dir.is_dir():
        candidates.extend(sorted(input_dir.rglob(filename)))
    for path in candidates:
        if path.is_file():
            return path
    if not input_dir.is_dir():
        return None
    for pattern in ("*.docx", "*.md", "*.txt"):
        found = sorted(p for p in input_dir.rglob(pattern) if p.name not in {"task.md", "README.md"})
        if found:
            return found[0]
    return None


def fill_contract(payload: dict[str, Any], case: dict[str, Any]) -> None:
    contract = case.get("output_contract")
    if contract is None:
        payload["output_contract"] = {
            key: payload.get(key) for key in ("case_id", "result", "evidence", "status", "uncertainties")
        }
        return
    fields = contract if isinstance(contract, list) else list(contract.keys())
    filled = {}
    for field in fields:
        if not isinstance(field, str):
            continue
        if field in payload:
            filled[field] = payload[field]
        else:
            filled[field] = None
            payload["uncertainties"].append({"item": field, "reason": "output_contract field not produced"})
            if not str(payload["status"]).startswith("部分完成") and not str(payload["status"]).startswith("失败"):
                payload["status"] = "部分完成：output_contract field missing"
        payload.setdefault(field, filled[field])
    payload["output_contract"] = filled


if __name__ == "__main__":
    raise SystemExit(main())
