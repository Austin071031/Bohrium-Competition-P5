#!/usr/bin/env python3
"""Minimal fidelity-rewrite skeleton: extract numbered Word passages, apply
bounded mechanical cleanup, and write /app/output/result.json.

shortcut: only whitespace collapse and exact consecutive-sentence dedupe;
upgrade when a later version must also compress non-identical AI boilerplate.
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TARGET_RE = re.compile(r"\bE(\d{2})\b")
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")
CASE_NAMES = ("case.json", "input.json")
STATUS_MAP = {
    "success": "成功",
    "partial": "部分完成",
    "undetermined": "无法判断",
    "failed": "失败",
}

# Citation-like spans kept only for the checklist; never moved or invented.
CITATION_RE = re.compile(
    r"[\(（][^()（）]*(?:19|20)\d{2}[^()（）]*[\)）]|\[[0-9][0-9,\s–-]*\]"
)
LABEL_RE = re.compile(r"^(E\d{2})(\s*)(.*)$", re.S)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    input_dir: Path = args.input
    work_dir: Path = args.work
    output_dir: Path = args.output
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    payload, outcome, status_reason = run_pipeline(input_dir, work_dir)
    payload["outcome"] = outcome
    payload["status"] = STATUS_MAP[outcome]
    payload["status_reason"] = status_reason
    if outcome == "failed":
        payload["status"] = f"失败：{status_reason}"

    out_path = output_dir / "result.json"
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Fidelity rewrite skeleton")
    p.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    p.add_argument("--work", type=Path, default=DEFAULT_WORK)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return p.parse_args(argv)


def run_pipeline(input_dir: Path, work_dir: Path) -> tuple[dict[str, Any], str, str]:
    uncertainties: list[dict[str, str]] = []
    evidence: list[dict[str, str]] = []
    case_path = find_case(input_dir)
    case: dict[str, Any] = {}
    if case_path is None:
        uncertainties.append(
            {
                "item": "case.json",
                "reason": "no case.json or input.json under the input directory",
            }
        )
    else:
        try:
            case = json.loads(case_path.read_text(encoding="utf-8"))
            if not isinstance(case, dict):
                uncertainties.append(
                    {
                        "item": str(case_path),
                        "reason": "case file is not a JSON object",
                    }
                )
                case = {}
        except (OSError, json.JSONDecodeError) as exc:
            uncertainties.append({"item": str(case_path), "reason": f"unreadable: {exc}"})
            case = {}

    case_id = str(case.get("case_id") or case.get("id") or "").strip()
    task_path = input_dir / "task.md"
    task_text = task_path.read_text(encoding="utf-8") if task_path.is_file() else ""

    docx_path = find_docx(input_dir, case, case_path)
    passages: list[dict[str, Any]] = []
    unnumbered: list[dict[str, Any]] = []
    plain_lines: list[str] = []

    if docx_path is None:
        uncertainties.append(
            {
                "item": "manuscript",
                "reason": "no .docx manuscript found under the input directory",
            }
        )
        outcome = "failed"
        status_reason = "missing Word manuscript; result.json still written"
    else:
        try:
            extracted = extract_paragraphs(docx_path)
        except Exception as exc:  # noqa: BLE001 — keep writing result.json
            uncertainties.append(
                {"item": str(docx_path), "reason": f"docx parse failed: {exc}"}
            )
            extracted = []
            outcome = "failed"
            status_reason = f"Word manuscript unreadable: {exc}"
        else:
            passages, unnumbered, plain_lines = classify_paragraphs(
                extracted, docx_path.name
            )
            outcome = "partial"
            status_reason = ""

    expected = expected_target_count(case, case_id, passages)
    result_passages, repair_notes, more_unc = rewrite_passages(passages, work_dir)
    uncertainties.extend(more_unc)

    found_ids = [p["target_id"] for p in result_passages]
    missing = [f"E{i:02d}" for i in range(1, expected + 1) if f"E{i:02d}" not in found_ids]
    if missing:
        uncertainties.append(
            {
                "item": "targets",
                "reason": "numbered targets not found: " + ", ".join(missing),
            }
        )

    if unnumbered:
        evidence.append(
            {
                "source": unnumbered[0]["source"],
                "locator": "unnumbered paragraphs",
                "basis": f"{len(unnumbered)} unnumbered paragraph(s) left untouched",
                "diff": "",
            }
        )

    if plain_lines:
        plain_path = work_dir / "passages.txt"
        plain_path.write_text("\n".join(plain_lines) + "\n", encoding="utf-8")

    (work_dir / "classifications.json").write_text(
        json.dumps(
            {
                "passages": passages,
                "unnumbered_count": len(unnumbered),
                "repairs": repair_notes,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    for item in result_passages:
        evidence.append(
            {
                "source": item["source"],
                "locator": item["evidence_locator"],
                "basis": item["fidelity_checklist"]["edits_applied"] or "retained",
                "diff": item["fidelity_checklist"]["diff_note"],
            }
        )

    if outcome != "failed":
        if missing:
            outcome = "partial"
            status_reason = "not all expected numbered targets were found"
        elif any(p["fidelity_checklist"].get("pending_review") for p in result_passages):
            outcome = "partial"
            status_reason = "all found targets rewritten; pending_review items remain"
        else:
            outcome = "success"
            status_reason = "all expected numbered targets have a replacement and checklist"
        # A mechanical skeleton does not claim full rhetorical improvement.
        if outcome == "success" and result_passages:
            outcome = "partial"
            status_reason = (
                "replacements and checklists written; rhetorical AI-style "
                "improvement beyond exact-duplicate compression is not claimed"
            )

    payload: dict[str, Any] = {
        "case_id": case_id or "unknown",
        "result": {
            "passages": [
                {
                    "target_id": p["target_id"],
                    "replacement": p["replacement"],
                    "fidelity_checklist": p["fidelity_checklist"],
                }
                for p in result_passages
            ],
            "expected_target_count": expected,
            "found_target_count": len(result_passages),
            "unnumbered_paragraphs_untouched": len(unnumbered),
        },
        "evidence": evidence,
        "uncertainties": uncertainties,
    }
    if task_text:
        payload["result"]["task_md_present"] = True

    prefill_contract(payload, case)
    return payload, outcome, status_reason


def find_case(input_dir: Path) -> Path | None:
    for name in CASE_NAMES:
        path = input_dir / name
        if path.is_file():
            return path
    return None


def _material_paths(case: dict[str, Any]) -> list[str]:
    keys = (
        "manuscript",
        "manuscript_path",
        "word",
        "docx",
        "input_word",
        "file",
    )
    found: list[str] = []
    for key in keys:
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            found.append(val.strip())
    materials = case.get("materials")
    if isinstance(materials, dict):
        for key in keys + ("word_file", "docx_file"):
            val = materials.get(key)
            if isinstance(val, str) and val.strip():
                found.append(val.strip())
    files = case.get("files")
    if isinstance(files, dict):
        for val in files.values():
            if isinstance(val, str) and val.lower().endswith(".docx"):
                found.append(val)
    if isinstance(files, list):
        for val in files:
            if isinstance(val, str) and val.lower().endswith(".docx"):
                found.append(val)
    return found


def find_docx(input_dir: Path, case: dict[str, Any], case_path: Path | None) -> Path | None:
    roots = [input_dir]
    if case_path is not None:
        roots.append(case_path.parent)
    for rel in _material_paths(case):
        rel_path = Path(rel)
        candidates = [rel_path] if rel_path.is_absolute() else [root / rel_path for root in roots]
        for cand in candidates:
            if cand.is_file() and cand.suffix.lower() == ".docx":
                return cand
    docxs = sorted(
        p
        for p in input_dir.rglob("*.docx")
        if p.is_file() and not any(part.startswith(".") for part in p.parts)
    )
    return docxs[0] if docxs else None


def expected_target_count(case: dict[str, Any], case_id: str, passages: list[dict[str, Any]]) -> int:
    for key in ("expected_target_count", "target_count", "n_targets"):
        val = case.get(key)
        if isinstance(val, int) and val > 0:
            return val
    cid = case_id.upper()
    if cid.startswith("P"):
        return 9
    if cid.startswith("C"):
        return 8
    return max(len(passages), 8)


def extract_paragraphs(docx_path: Path) -> list[dict[str, Any]]:
    with zipfile.ZipFile(docx_path) as zf:
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    paragraphs: list[dict[str, Any]] = []
    for idx, p_el in enumerate(root.iter(f"{{{W_NS}}}p"), start=1):
        text, highlighted = paragraph_text(p_el)
        if not text.strip():
            continue
        paragraphs.append(
            {
                "paragraph_index": idx,
                "text": text,
                "highlighted": highlighted,
                "source": docx_path.name,
            }
        )
    return paragraphs


def paragraph_text(p_el: ET.Element) -> tuple[str, str]:
    texts: list[str] = []
    highlighted: list[str] = []

    def walk(el: ET.Element, in_del: bool, highlighted_run: bool) -> None:
        tag = el.tag
        if tag == f"{{{W_NS}}}del":
            in_del = True
        if tag == f"{{{W_NS}}}r":
            highlighted_run = run_is_highlighted(el)
        if tag == f"{{{W_NS}}}t" and not in_del:
            chunk = el.text or ""
            texts.append(chunk)
            if highlighted_run:
                highlighted.append(chunk)
        for child in list(el):
            walk(child, in_del, highlighted_run)

    walk(p_el, in_del=False, highlighted_run=False)
    return "".join(texts), "".join(highlighted)


def run_is_highlighted(run_el: ET.Element) -> bool:
    rpr = run_el.find(f"{{{W_NS}}}rPr")
    if rpr is None:
        return False
    hl = rpr.find(f"{{{W_NS}}}highlight")
    if hl is None:
        return False
    val = (hl.get(f"{{{W_NS}}}val") or "").strip().lower()
    return val == "yellow"


def classify_paragraphs(
    extracted: list[dict[str, Any]], source_name: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    passages: list[dict[str, Any]] = []
    unnumbered: list[dict[str, Any]] = []
    plain_lines = ["# extracted paragraphs", f"# source: {source_name}", ""]
    for para in extracted:
        text = para["text"]
        ids = TARGET_RE.findall(text)
        unique_ids = []
        for n in ids:
            tid = f"E{n}"
            if tid not in unique_ids:
                unique_ids.append(tid)
        if not unique_ids:
            unnumbered.append(para)
            plain_lines.append(f"[unnumbered p{para['paragraph_index']}] {text}")
            continue
        # One paragraph may hold one target (usual) or several labels.
        spans = split_by_targets(text, unique_ids)
        for tid, span in spans:
            issues = classify_span(span)
            rec = {
                "target_id": tid,
                "source": source_name,
                "paragraph_index": para["paragraph_index"],
                "original": span,
                "highlighted": para["highlighted"] if len(spans) == 1 else "",
                "issues": issues,
            }
            passages.append(rec)
            plain_lines.append(f"[{tid} p{para['paragraph_index']}] {span}")
            rec["plain_line"] = len(plain_lines)
    return passages, unnumbered, plain_lines


def split_by_targets(text: str, target_ids: list[str]) -> list[tuple[str, str]]:
    if len(target_ids) == 1:
        return [(target_ids[0], text)]
    pattern = re.compile(r"(?=E\d{2}\b)")
    chunks = [c for c in pattern.split(text) if c.strip()]
    out: list[tuple[str, str]] = []
    for chunk in chunks:
        m = TARGET_RE.search(chunk)
        if not m:
            continue
        out.append((f"E{m.group(1)}", chunk.strip()))
    if not out:
        return [(target_ids[0], text)]
    return out


def split_label(text: str) -> tuple[str, str, str]:
    m = LABEL_RE.match(text)
    if not m:
        return "", "", text
    return m.group(1), m.group(2), m.group(3)


def classify_span(text: str) -> list[str]:
    issues: list[str] = []
    _label, _sep, body = split_label(text)
    if re.search(r"\s{2,}", body) or "\n" in body or "\t" in body:
        issues.append("messy_whitespace")
    sentences = split_sentences(normalize_ws(body))
    for i in range(1, len(sentences)):
        if sentences[i] == sentences[i - 1]:
            issues.append("exact_duplicate_sentence")
            break
    if not issues:
        issues.append("already_clear")
    return issues


def normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    buf: list[str] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        buf.append(ch)
        if ch in "。！？":
            piece = "".join(buf).strip()
            if piece:
                out.append(piece)
            buf = []
        elif ch in ".!?":
            nxt = text[i + 1] if i + 1 < n else ""
            prv = text[i - 1] if i else ""
            if ch == "." and prv.isdigit() and nxt.isdigit():
                pass
            elif nxt == "" or nxt.isspace() or nxt in "\"'”’）)":
                piece = "".join(buf).strip()
                if piece:
                    out.append(piece)
                buf = []
        i += 1
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def rewrite_passages(
    passages: list[dict[str, Any]], work_dir: Path
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, str]]]:
    results: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    uncertainties: list[dict[str, str]] = []
    for para in passages:
        original = para["original"]
        repaired, applied = bounded_repair(original)
        checklist = build_checklist(para, original, repaired, applied)
        locator = f"passages.txt:{para.get('plain_line', 0)}"
        item = {
            "target_id": para["target_id"],
            "source": para["source"],
            "replacement": repaired,
            "evidence_locator": locator,
            "fidelity_checklist": checklist,
        }
        results.append(item)
        notes.append(
            {
                "target_id": para["target_id"],
                "issues": para["issues"],
                "edits": applied,
            }
        )
        if checklist["pending_review"]:
            uncertainties.append(
                {
                    "item": para["target_id"],
                    "reason": "; ".join(checklist["pending_review"]),
                }
            )
    return results, notes, uncertainties


def bounded_repair(original: str) -> tuple[str, list[str]]:
    label, sep, body = split_label(original)
    applied: list[str] = []
    text = body
    collapsed = normalize_ws(text)
    if collapsed != text.strip() or text != text.strip():
        applied.append("R01_whitespace")
        text = collapsed
    else:
        text = collapsed

    sentences = split_sentences(text)
    kept: list[str] = []
    dropped = 0
    for sent in sentences:
        if kept and sent == kept[-1]:
            dropped += 1
            continue
        kept.append(sent)
    if dropped:
        applied.append("R02_exact_duplicate_sentence")
        text = join_sentences(kept)

    if not applied:
        applied.append("R03_retained")
    if label:
        text = f"{label}{sep or ' '}{text}" if text else label
    return text, applied


def join_sentences(sentences: list[str]) -> str:
    if not sentences:
        return ""
    out: list[str] = [sentences[0]]
    for i, sent in enumerate(sentences[1:], start=1):
        prev_ch = sentences[i - 1][-1] if sentences[i - 1] else ""
        if prev_ch in "。！？":
            out.append(sent)
        else:
            out.append(" " + sent)
    return "".join(out)


def build_checklist(
    para: dict[str, Any], original: str, repaired: str, applied: list[str]
) -> dict[str, Any]:
    orig_citations = CITATION_RE.findall(original)
    new_citations = CITATION_RE.findall(repaired)
    numbers_orig = re.findall(r"(?<![A-Za-z])\d+(?:\.\d+)?", original)
    numbers_new = re.findall(r"(?<![A-Za-z])\d+(?:\.\d+)?", repaired)
    pending: list[str] = []
    if orig_citations != new_citations:
        pending.append("citation span changed during mechanical cleanup")
    if numbers_orig != numbers_new:
        pending.append("numeric tokens changed during mechanical cleanup")

    status = "retained" if applied == ["R03_retained"] else "mechanically_edited"
    diff_note = "no textual change" if repaired == normalize_ws(original) and applied == ["R03_retained"] else (
        f"edits={applied}"
    )
    if repaired == normalize_ws(original) and "R02_exact_duplicate_sentence" not in applied:
        if "R01_whitespace" in applied:
            diff_note = "whitespace normalized only"
        else:
            diff_note = "no textual change"

    return {
        "target_id": para["target_id"],
        "original": original,
        "replacement": repaired,
        "paragraph_index": para["paragraph_index"],
        "issues": para["issues"],
        "edits_applied": ", ".join(applied),
        "facts_preserved": "draft: numbers and citation strings compared; no semantic adjudication",
        "conditions_preserved": "draft: original condition wording kept except dropped exact-duplicate sentences",
        "citations_preserved": orig_citations == new_citations,
        "citations_original": orig_citations,
        "citations_rewritten": new_citations,
        "evidence_relation_preserved": "draft: no relation words were rewritten by this skeleton",
        "claim_strength_preserved": "draft: no hedging or strength words were rewritten by this skeleton",
        "research_status_not_completed": "draft: status verbs were not rewritten by this skeleton",
        "locked_unnumbered_untouched": True,
        "pending_review": pending,
        "status": status,
        "diff_note": diff_note,
        "numbers_original": numbers_orig,
        "numbers_rewritten": numbers_new,
    }


def prefill_contract(payload: dict[str, Any], case: dict[str, Any]) -> None:
    contract = case.get("output_contract")
    if contract is None:
        payload["output_contract"] = {
            "case_id": payload.get("case_id"),
            "result": payload.get("result"),
            "evidence": payload.get("evidence"),
            "status": payload.get("status"),
            "uncertainties": payload.get("uncertainties"),
        }
        return
    if isinstance(contract, list):
        filled: dict[str, Any] = {}
        for field in contract:
            if not isinstance(field, str):
                continue
            if field in payload:
                filled[field] = payload[field]
            else:
                filled[field] = {"draft": True, "observed": "field not produced by this skeleton"}
        payload["output_contract"] = filled
        for key, val in filled.items():
            payload.setdefault(key, val)
        return
    if isinstance(contract, dict):
        filled = {}
        for key, val in contract.items():
            if key in payload and payload[key] not in (None, "", [], {}):
                filled[key] = payload[key]
            elif key in payload:
                filled[key] = payload[key]
            else:
                filled[key] = {
                    "draft": True,
                    "observed": f"not determined; case template was {json.dumps(val, ensure_ascii=False)}",
                }
        payload["output_contract"] = filled
        for key, val in filled.items():
            if key not in payload:
                payload[key] = val
        return
    payload["output_contract"] = {
        "draft": True,
        "observed": f"unsupported output_contract type: {type(contract).__name__}",
    }


if __name__ == "__main__":
    raise SystemExit(main())
