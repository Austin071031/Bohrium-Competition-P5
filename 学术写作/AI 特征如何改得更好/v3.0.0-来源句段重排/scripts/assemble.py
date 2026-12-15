#!/usr/bin/env python3
"""Reassemble a flagged passage from clauses copied out of that same passage.

shortcut: a fact clause moves in front only when it has no negation and no
citation; upgrade when a later version may reattach those clauses.
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WN = "{%s}" % W
LABEL_RE = re.compile(r"(E\d{2})")
def split_clauses(text: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    for i, ch in enumerate(text):
        buf.append(ch)
        if ch in "。！？；;!?":
            parts.append("".join(buf))
            buf = []
        elif ch == ".":
            prev = text[i - 1] if i else ""
            nxt = text[i + 1] if i + 1 < len(text) else ""
            if not (prev.isdigit() and nxt.isdigit()):
                parts.append("".join(buf))
                buf = []
    if "".join(buf).strip():
        parts.append("".join(buf))
    return [part for part in parts if part.strip()]
NUM_RE = re.compile(r"\d+(?:\.\d+)?%?")
CITE_RE = re.compile(
    r"\([^)\n]{0,80}(?:19|20)\d{2}[^)\n]{0,40}\)"
    r"|［[^］]{0,40}(?:19|20)\d{2}[^］]{0,20}］"
    r"|\[[0-9][0-9,\s\-–]{0,24}\]"
)
NEG_RE = re.compile(
    r"\b(?:not|no|never|without|nor)\b|尚未|没有|无法|并非|未开展|不是|不能|未能|并不",
    re.I,
)
STATUS_RE = re.compile(
    r"\b(?:planned|proposed|example|illustration)\b|计划|拟验证|待验证|待冻结|示例|尚未",
    re.I,
)
WORD_RE = re.compile(r"[A-Za-z]+|\d+(?:\.\d+)?|[\u4e00-\u9fff]+")
LEADINS = (
    "it is important to note that ",
    "it is worth noting that ",
    "in conclusion, ",
    "overall, ",
    "值得注意的是，",
    "值得注意的是",
    "综上所述，",
    "综上所述",
    "总而言之，",
    "总而言之",
    "众所周知，",
    "众所周知",
)
STATUS_TEXT = {"success": "成功", "partial": "部分完成", "failed": "失败"}


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    args.work.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    payload = assemble(args.input, args.work)
    (args.output / "result.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return 0


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Provenance clause reassembly")
    p.add_argument("--input", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output"))
    return p.parse_args(argv)


def assemble(input_dir: Path, work_dir: Path) -> dict[str, Any]:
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
            uncertainties.append({"item": str(case_path.name), "reason": f"invalid json: {exc}"})
    case_id = str(case.get("case_id") or "")
    manuscript = find_manuscript(input_dir, case)
    passages: list[dict[str, Any]] = []
    locked: list[dict[str, str]] = []
    comments: list[str] = []
    if manuscript is None:
        uncertainties.append({"item": "manuscript", "reason": "no .docx, .md, or .txt manuscript"})
        outcome = "failed"
        reason = "manuscript missing"
    else:
        if manuscript.suffix.lower() == ".docx":
            paragraphs, comments = read_docx(manuscript)
        else:
            paragraphs = read_text(manuscript)
        for para in paragraphs:
            if para["target_id"]:
                passages.append(finish_passage(para, manuscript.name))
            else:
                locked.append({"text": para["text"], "locator": para["locator"]})
        if comments:
            evidence.append({"kind": "author_comments", "source": manuscript.name, "comments": comments})
            uncertainties.append(
                {"item": "author_comments", "reason": "comments were recorded and not applied as edits"}
            )
        expected = int(case.get("expected_target_count") or (8 if case_id.startswith("C0") else len(passages)))
        found = {p["target_id"] for p in passages}
        for n in range(1, expected + 1):
            tid = f"E{n:02d}"
            if tid not in found:
                uncertainties.append({"item": tid, "reason": "numbered target missing from manuscript"})
        outcome = "partial" if uncertainties else "success"
        reason = "provenance reassembly finished" if outcome == "success" else "see uncertainties"
        if not passages and manuscript is not None:
            outcome, reason = "failed", "no numbered targets"
    for item in passages:
        evidence.append(
            {
                "target_id": item["target_id"],
                "locator": item["fidelity_checklist"]["locator"],
                "actions": [row["action"] for row in item["fidelity_checklist"]["provenance"]],
            }
        )
    for row in locked:
        evidence.append({"kind": "locked_paragraph", "locator": row["locator"], "unchanged": True})
    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": {
            "passages": [
                {"target_id": p["target_id"], "replacement": p["replacement"], "fidelity_checklist": p["fidelity_checklist"]}
                for p in passages
            ],
            "locked_paragraph_count": len(locked),
        },
        "evidence": evidence,
        "status": STATUS_TEXT[outcome] if outcome == "success" else f"{STATUS_TEXT[outcome]}：{reason}",
        "uncertainties": uncertainties,
    }
    fill_contract(payload, case)
    (work_dir / "provenance.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload


def finish_passage(para: dict[str, Any], source_name: str) -> dict[str, Any]:
    parts: list[str] = []
    provenance: list[dict[str, Any]] = []
    reverted = False
    for seg in para["segments"]:
        if not seg["editable"]:
            parts.append(seg["text"])
            provenance.append(
                {"source_index": None, "text": seg["text"], "action": "locked_copy", "dest_index": None}
            )
            continue
        rewritten, ledger, did_revert = rewrite_editable(seg["text"])
        parts.append(rewritten)
        provenance.extend(ledger)
        reverted = reverted or did_revert
    replacement = "".join(parts)
    if not numbers_kept(para["text"], replacement) or not cites_kept(para["text"], replacement):
        replacement = para["text"]
        provenance = [{"source_index": 0, "text": para["text"], "action": "reverted_protected_token", "dest_index": 0}]
        reverted = True
    checklist = {
        "target_id": para["target_id"],
        "original": para["text"],
        "replacement": replacement,
        "locator": f"{source_name}:{para['locator']}",
        "provenance": provenance,
        "numbers_original": NUM_RE.findall(para["text"]),
        "numbers_rewritten": NUM_RE.findall(replacement),
        "citations_original": CITE_RE.findall(para["text"]),
        "citations_rewritten": CITE_RE.findall(replacement),
        "status": "reverted" if reverted else ("edited" if replacement != para["text"] else "retained"),
        "reason": "novel or protected token; original kept" if reverted else "copied clauses only",
    }
    return {"target_id": para["target_id"], "replacement": replacement, "fidelity_checklist": checklist}


def rewrite_editable(text: str) -> tuple[str, list[dict[str, Any]], bool]:
    label, body = peel_label(text)
    clauses = split_clauses(body)
    if not clauses:
        return text, [{"source_index": 0, "text": text, "action": "retain", "dest_index": 0}], False
    kept: list[str] = []
    ledger: list[dict[str, Any]] = []
    seen: list[str] = []
    for i, clause in enumerate(clauses):
        current, action = strip_lead(clause)
        if action == "drop_leadin":
            ledger.append({"source_index": i, "text": clause.strip(), "action": action, "dest_index": None})
            continue
        if norm(current) in seen and tokens_survive(current, "".join(kept)):
            ledger.append({"source_index": i, "text": current.strip(), "action": "drop_duplicate", "dest_index": None})
            continue
        seen.append(norm(current))
        ledger.append({"source_index": i, "text": current.strip(), "action": action, "dest_index": len(kept)})
        kept.append(current)
    if len(kept) >= 2 and not protected(kept[0]):
        for j in range(1, len(kept)):
            if has_number(kept[j]) and not has_negation(kept[j]) and not has_citation(kept[j]):
                moved = kept.pop(j)
                kept.insert(0, moved)
                ledger.append({"source_index": j, "text": moved.strip(), "action": "move_front", "dest_index": 0})
                break
    assembled = join_clauses(kept)
    if not word_subset(assembled, body) or not numbers_kept(body, assembled) or not cites_kept(body, assembled):
        return text, [{"source_index": 0, "text": text.strip(), "action": "reverted_novel_token", "dest_index": 0}], True
    return label + assembled, ledger, False


def peel_label(text: str) -> tuple[str, str]:
    m = re.match(r"^(\s*)(E\d{2})(\s+)", text)
    if not m:
        return "", text
    return m.group(2) + m.group(3), text[m.end() :]


def strip_lead(clause: str) -> tuple[str, str]:
    raw = clause
    leading_ws = raw[: len(raw) - len(raw.lstrip())]
    body = raw.lstrip()
    for lead in LEADINS:
        if body.lower().startswith(lead.lower()) and not protected(lead):
            rest = body[len(lead) :]
            if rest.strip():
                return leading_ws + rest, "strip_lead"
            return "", "drop_leadin"
    return clause, "keep"


def protected(text: str) -> bool:
    return bool(has_number(text) or has_citation(text) or has_negation(text) or STATUS_RE.search(text))


def has_number(text: str) -> bool:
    return bool(NUM_RE.search(text))


def has_citation(text: str) -> bool:
    return bool(CITE_RE.search(text))


def has_negation(text: str) -> bool:
    return bool(NEG_RE.search(text))


def tokens_survive(clause: str, kept_text: str) -> bool:
    return numbers_kept(clause, kept_text) and cites_kept(clause, kept_text)


def numbers_kept(source: str, dest: str) -> bool:
    have = Counter(NUM_RE.findall(dest))
    # Presence, not duplicate count: a repeated sentence may be dropped once.
    return set(NUM_RE.findall(source)) <= set(have)


def cites_kept(source: str, dest: str) -> bool:
    return set(CITE_RE.findall(source)) <= set(CITE_RE.findall(dest))


def word_subset(assembled: str, source: str) -> bool:
    have = Counter(w.lower() for w in WORD_RE.findall(source))
    need = Counter(w.lower() for w in WORD_RE.findall(assembled))
    return all(need[w] <= have[w] for w in need)


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def join_clauses(clauses: list[str]) -> str:
    out = ""
    for clause in clauses:
        if out and not out[-1].isspace() and clause[:1] and not clause[:1].isspace():
            out += " "
        out += clause
    return out.strip()


def read_text(path: Path) -> list[dict[str, Any]]:
    rows = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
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
        segments.append({"text": line, "editable": bool(LABEL_RE.search(line))})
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
        highlight = run.find(f"{WN}rPr/{WN}highlight")
        editable = highlight is not None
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
    return None


def find_manuscript(input_dir: Path, case: dict[str, Any]) -> Path | None:
    rel = case.get("manuscript") or (case.get("material") or {}).get("path")
    if isinstance(rel, str):
        candidate = input_dir / rel
        if candidate.is_file():
            return candidate
    if not input_dir.is_dir():
        return None
    for pattern in ("*.docx", "*.md", "*.txt"):
        found = sorted(input_dir.glob(pattern))
        if found:
            return found[0]
    return None


def fill_contract(payload: dict[str, Any], case: dict[str, Any]) -> None:
    contract = case.get("output_contract")
    if contract is None:
        payload["output_contract"] = {key: payload.get(key) for key in ("case_id", "result", "evidence", "status", "uncertainties")}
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
