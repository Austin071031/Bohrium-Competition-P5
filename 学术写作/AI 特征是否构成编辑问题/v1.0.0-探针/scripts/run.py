#!/usr/bin/env python3
"""Minimal editorial-judgment skeleton: list script-flagged Word candidates,
record surface features, and write /app/output/result.json.

Does not rewrite the manuscript. A form trigger is not treated as an
automatic editing problem. This skeleton does not adjudicate harm, so
verdicts stay 应保留 and outcome is usually partial.

shortcut: no semantic editorial policy; upgrade when a later version must
decide 应修改 vs 应保留 from context.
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
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")
CASE_NAMES = ("case.json", "input.json")
ID_RE = re.compile(r"(?<![A-Za-z0-9])([CP]\d{2}-\d+)(?![A-Za-z0-9])")
STATUS_MAP = {
    "success": "成功",
    "partial": "部分完成",
    "undetermined": "无法判断",
    "failed": "失败",
}
DEFAULT_COUNTS = {"C01": 8, "C02": 8, "C03": 12, "P01": None}
WS_RE = re.compile(r"[ \t\u00a0\u3000]+")
FEATURE_PATTERNS = (
    ("numbered_structure", re.compile(r"首先|其次|再次|第一|第二|第三|（[0-9]）|\([0-9]\)")),
    ("emphasis", re.compile(r"至关重要|重要意义|需要强调|值得注意")),
    ("comparison", re.compile(r"相比|较之|高于|低于|优于")),
    ("connective", re.compile(r"然而|因此|综上所述|总之")),
    ("definition", re.compile(r"定义为|是指|界定为")),
    ("method_order", re.compile(r"顺序|步骤|按以下")),
    ("evidence_or_scope_boundary", re.compile(r"仅适用|不适用于|尚不能|证据尚|限于")),
)
FUNCTION_FROM_FEATURE = {
    "definition": "formal definition",
    "method_order": "method sequence",
    "evidence_or_scope_boundary": "evidence limit or conclusion boundary",
}
CANDIDATE_KEYS = (
    "candidates",
    "candidate_list",
    "script_candidates",
    "anchors",
    "items",
)
DOCX_KEYS = (
    "manuscript",
    "manuscript_path",
    "word",
    "word_path",
    "docx",
    "docx_path",
)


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
    contract = payload.get("output_contract")
    if isinstance(contract, dict):
        contract["status"] = payload["status"]
        contract["case_id"] = payload.get("case_id") or contract.get("case_id")
        contract["result"] = payload.get("result")
        contract["evidence"] = payload.get("evidence")
        contract["uncertainties"] = payload.get("uncertainties")

    out_path = output_dir / "result.json"
    out_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="AI-feature editorial judgment skeleton")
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
            raw = json.loads(case_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                case = raw
            else:
                uncertainties.append(
                    {
                        "item": str(case_path),
                        "reason": "case file is not a JSON object",
                    }
                )
        except (OSError, json.JSONDecodeError) as exc:
            uncertainties.append({"item": str(case_path), "reason": f"unreadable: {exc}"})

    case_id = str(case.get("case_id") or case.get("id") or "").strip()
    task_path = first_existing(input_dir, ("task.md", "task-instruction.txt"))
    if task_path is not None:
        try:
            task_text = task_path.read_text(encoding="utf-8")
        except OSError as exc:
            task_text = ""
            uncertainties.append({"item": str(task_path), "reason": f"unreadable: {exc}"})
    else:
        task_text = ""

    listed = collect_listed_candidates(case)
    docx_path = find_docx(input_dir, case, case_path)
    paragraphs: list[dict[str, Any]] = []
    outcome = "partial"
    status_reason = "skeleton does not adjudicate whether a form trigger is an editing problem"

    if docx_path is None:
        uncertainties.append(
            {
                "item": "manuscript",
                "reason": "no .docx manuscript found under the input directory",
            }
        )
        if not listed:
            outcome = "failed"
            status_reason = "missing Word manuscript and candidate list; result.json still written"
    else:
        try:
            paragraphs = extract_paragraphs(docx_path)
        except Exception as exc:  # noqa: BLE001 — still write result.json
            uncertainties.append(
                {"item": str(docx_path), "reason": f"docx parse failed: {exc}"}
            )
            if not listed:
                outcome = "failed"
                status_reason = f"unreadable Word manuscript: {exc}"

    dump_lines = write_candidates_dump(work_dir, paragraphs, task_text, case_id)
    ids = decide_candidate_ids(case_id, listed, paragraphs, uncertainties)
    judgments = []
    for cid in ids:
        judgments.append(
            judge_one(cid, listed.get(cid, {}), paragraphs, dump_lines, uncertainties)
        )

    expected = expected_count(case, case_id)
    if expected is not None and len(judgments) != expected:
        uncertainties.append(
            {
                "item": "candidate_count",
                "reason": f"found {len(judgments)} candidates, expected {expected}",
            }
        )

    missing_fields = delivery_gaps(judgments)
    for gap in missing_fields:
        uncertainties.append({"item": "delivery", "reason": gap})

    (work_dir / "classifications.json").write_text(
        json.dumps(
            {
                "case_id": case_id,
                "candidate_ids": ids,
                "listed_only": bool(listed),
                "judgments": judgments,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    for item in judgments:
        evidence.append(
            {
                "candidate_id": item["candidate_id"],
                "locator": item["evidence_locator"],
                "quote": item["evidence_quote"],
            }
        )

    result = {"judgments": judgments}
    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": result,
        "evidence": evidence,
        "status": "",
        "uncertainties": uncertainties,
    }
    payload = prefill_contract(case, payload)
    payload["task_present"] = bool(task_text)
    payload["manuscript"] = str(docx_path) if docx_path else ""
    payload["rewrite_performed"] = False
    payload["candidate_scope_expanded"] = False
    if case_id == "" and judgments:
        uncertainties.append(
            {
                "item": "case_id",
                "reason": "case_id missing; left empty and marked draft in output_contract",
            }
        )
    if outcome != "failed":
        outcome = "partial"
        status_reason = (
            "skeleton landed per-candidate judgments but did not semantically "
            "adjudicate 应修改 vs 应保留; all verdicts are 应保留 (draft)"
        )
    return payload, outcome, status_reason


def find_case(input_dir: Path) -> Path | None:
    if not input_dir.is_dir():
        return None
    for name in CASE_NAMES:
        p = input_dir / name
        if p.is_file():
            return p
    found: list[Path] = []
    for name in CASE_NAMES:
        found.extend(p for p in input_dir.rglob(name) if p.is_file())
    if not found:
        return None
    found.sort(key=lambda p: (len(p.parts), str(p)))
    return found[0]


def first_existing(input_dir: Path, names: tuple[str, ...]) -> Path | None:
    if not input_dir.is_dir():
        return None
    for name in names:
        p = input_dir / name
        if p.is_file():
            return p
    found: list[Path] = []
    for name in names:
        found.extend(p for p in input_dir.rglob(name) if p.is_file())
    if not found:
        return None
    found.sort(key=lambda p: (len(p.parts), str(p)))
    return found[0]


def find_docx(input_dir: Path, case: dict[str, Any], case_path: Path | None) -> Path | None:
    bases = [input_dir]
    if case_path is not None:
        bases.append(case_path.parent)
    named = named_docx(case)
    if named:
        for base in bases:
            p = (base / named).resolve() if not Path(named).is_absolute() else Path(named)
            if p.is_file():
                return p
    if not input_dir.is_dir():
        return None
    docs = sorted(
        (p for p in input_dir.rglob("*.docx") if p.is_file() and not p.name.startswith("~$")),
        key=lambda p: (len(p.parts), str(p)),
    )
    return docs[0] if docs else None


def named_docx(case: dict[str, Any]) -> str:
    for key in DOCX_KEYS:
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    materials = case.get("materials")
    if isinstance(materials, dict):
        for key in DOCX_KEYS:
            val = materials.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return ""


def collect_listed_candidates(case: dict[str, Any]) -> dict[str, dict[str, Any]]:
    raw = None
    for key in CANDIDATE_KEYS:
        if key in case:
            raw = case[key]
            break
    if raw is None:
        return {}
    out: dict[str, dict[str, Any]] = {}
    if isinstance(raw, dict):
        items = raw.items()
        for cid, meta in items:
            rec = meta if isinstance(meta, dict) else {"text": meta}
            cid_s = str(rec.get("candidate_id") or rec.get("id") or cid).strip()
            if cid_s:
                out[cid_s] = rec
        return out
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str) and item.strip():
                out[item.strip()] = {"id": item.strip()}
            elif isinstance(item, dict):
                cid_s = str(item.get("candidate_id") or item.get("id") or "").strip()
                if cid_s:
                    out[cid_s] = item
    return out


def extract_paragraphs(docx_path: Path) -> list[dict[str, Any]]:
    with zipfile.ZipFile(docx_path) as zf:
        xml = zf.read("word/document.xml")
    root = ET.fromstring(xml)
    paras: list[dict[str, Any]] = []
    for idx, p in enumerate(root.iter(f"{{{W_NS}}}p")):
        parts: list[str] = []
        highlighted: list[str] = []
        for node in p.iter():
            if node.tag != f"{{{W_NS}}}r":
                continue
            text = "".join(t.text or "" for t in node.iter(f"{{{W_NS}}}t"))
            if not text:
                continue
            parts.append(text)
            if run_is_highlighted(node):
                highlighted.append(text)
        full = "".join(parts)
        if not full.strip() and not highlighted:
            continue
        paras.append(
            {
                "paragraph_index": idx,
                "text": full,
                "highlighted": "".join(highlighted),
                "ids": ID_RE.findall(full),
            }
        )
    return paras


def run_is_highlighted(run: ET.Element) -> bool:
    for hl in run.iter(f"{{{W_NS}}}highlight"):
        if (hl.get(f"{{{W_NS}}}val") or "").strip():
            return True
    for shd in run.iter(f"{{{W_NS}}}shd"):
        fill = (shd.get(f"{{{W_NS}}}fill") or "").strip().upper()
        if fill and fill not in {"AUTO", "FFFFFF", "NONE"}:
            return True
    return False


def write_candidates_dump(
    work_dir: Path, paragraphs: list[dict[str, Any]], task_text: str, case_id: str
) -> list[str]:
    lines = [f"# case_id={case_id or 'unknown'}"]
    if task_text:
        lines.append("# task.md is present (not dumped in full)")
    if not paragraphs:
        lines.append("# no paragraphs extracted")
    for para in paragraphs:
        high = para["highlighted"]
        mark = " highlight=" + normalize_ws(high) if high.strip() else ""
        line = f"P{para['paragraph_index']}:{normalize_ws(para['text'])}{mark}"
        para["dump_line"] = len(lines) + 1
        lines.append(line)
    path = work_dir / "candidates.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return lines


def decide_candidate_ids(
    case_id: str,
    listed: dict[str, dict[str, Any]],
    paragraphs: list[dict[str, Any]],
    uncertainties: list[dict[str, str]],
) -> list[str]:
    if listed:
        extra = []
        for para in paragraphs:
            for cid in para["ids"]:
                if cid not in listed:
                    extra.append(cid)
            high = para.get("highlighted") or ""
            if high.strip():
                high_ids = ID_RE.findall(high)
                for cid in high_ids:
                    if cid not in listed:
                        extra.append(cid)
        extras = sorted(set(extra))
        if extras:
            uncertainties.append(
                {
                    "item": "candidate_scope",
                    "reason": "docx contained ids or highlights not in the input list; ignored: "
                    + ", ".join(extras),
                }
            )
        return list(listed.keys())

    ids: list[str] = []
    seen = set()
    prefix = case_id if re.fullmatch(r"[CP]\d{2}", case_id or "") else ""
    for para in paragraphs:
        source = para["highlighted"] or para["text"]
        found = ID_RE.findall(source)
        if prefix:
            found = [c for c in found if c.startswith(prefix + "-")] or found
        for cid in found:
            if cid not in seen:
                seen.add(cid)
                ids.append(cid)
        if (para["highlighted"] or "").strip() and not found:
            uncertainties.append(
                {
                    "item": f"paragraph_{para['paragraph_index']}",
                    "reason": "highlighted span has no candidate id; not added",
                }
            )
    return ids


def expected_count(case: dict[str, Any], case_id: str) -> int | None:
    for key in ("expected_candidate_count", "expected_target_count", "candidate_count"):
        val = case.get(key)
        if isinstance(val, int) and val >= 0:
            return val
        if isinstance(val, str) and val.isdigit():
            return int(val)
    return DEFAULT_COUNTS.get(case_id)


def judge_one(
    cid: str,
    meta: dict[str, Any],
    paragraphs: list[dict[str, Any]],
    dump_lines: list[str],
    uncertainties: list[dict[str, str]],
) -> dict[str, Any]:
    para = locate_paragraph(cid, paragraphs)
    raw_text = ""
    locator = "candidates.txt:1"
    if para is not None:
        raw_text = (para.get("highlighted") or "").strip() or para.get("text") or ""
        raw_text = strip_leading_id(cid, raw_text)
        locator = f"candidates.txt:{para.get('dump_line', 1)}"
    elif isinstance(meta.get("text") or meta.get("span") or meta.get("quote"), str):
        raw_text = str(meta.get("text") or meta.get("span") or meta.get("quote"))
        locator = "candidates.txt:1"
        uncertainties.append(
            {
                "item": cid,
                "reason": "id not found in the manuscript; used list text only",
            }
        )
    else:
        uncertainties.append(
            {
                "item": cid,
                "reason": "candidate id not located in the manuscript or list text",
            }
        )

    cleaned = normalize_ws(raw_text)
    features = observe_features(cleaned)
    function = contextual_function(features)
    return {
        "candidate_id": cid,
        "expression_features": features["description"],
        "feature_labels": features["labels"],
        "verdict": "应保留",
        "verdict_basis": "draft: skeleton does not treat a form trigger as an editing problem",
        "contextual_function": function,
        "evidence_quote": cleaned,
        "evidence_locator": locator,
        "handling_direction": (
            "应保留：不改写原文，不删除或削弱该候选现有信息；"
            "形式命中不作为应修改的依据。"
        ),
        "repairs_applied": ["R01_whitespace_normalize_in_quote_only"],
    }


def locate_paragraph(cid: str, paragraphs: list[dict[str, Any]]) -> dict[str, Any] | None:
    highlighted_hits = [p for p in paragraphs if cid in ID_RE.findall(p.get("highlighted") or "")]
    if highlighted_hits:
        return highlighted_hits[0]
    text_hits = [p for p in paragraphs if cid in p.get("ids") or cid in (p.get("text") or "")]
    if text_hits:
        return text_hits[0]
    return None


def strip_leading_id(cid: str, text: str) -> str:
    pat = re.compile(r"^\s*" + re.escape(cid) + r"\s*[:：,]?\s*")
    return pat.sub("", text, count=1)


def normalize_ws(text: str) -> str:
    return WS_RE.sub(" ", (text or "").strip())


def observe_features(text: str) -> dict[str, Any]:
    labels = [name for name, pat in FEATURE_PATTERNS if pat.search(text)]
    if labels:
        desc = (
            "observed surface labels: "
            + ", ".join(labels)
            + "; a form trigger is not an automatic official-list hit and is not an automatic 应修改"
        )
    elif text:
        desc = "surface wording recorded in ordinary language; no mechanical label fired"
    else:
        desc = "no candidate text available to describe"
    return {"labels": labels, "description": desc}


def contextual_function(features: dict[str, Any]) -> str:
    for label in features["labels"]:
        if label in FUNCTION_FROM_FEATURE:
            return (
                f"{FUNCTION_FROM_FEATURE[label]} "
                "(draft: mechanical cue only, not a semantic adjudication)"
            )
    return (
        "draft: contextual function not mechanically determined; "
        "form trigger is not treated as an editing problem"
    )


def delivery_gaps(judgments: list[dict[str, Any]]) -> list[str]:
    required = (
        "candidate_id",
        "expression_features",
        "verdict",
        "contextual_function",
        "evidence_quote",
        "evidence_locator",
        "handling_direction",
    )
    gaps = []
    for item in judgments:
        missing = [k for k in required if not str(item.get(k) or "").strip()]
        if missing:
            gaps.append(f"{item.get('candidate_id')}: missing {', '.join(missing)}")
        verdict = item.get("verdict")
        if verdict not in ("应修改", "应保留"):
            gaps.append(f"{item.get('candidate_id')}: verdict is not 应修改 or 应保留")
    return gaps


def prefill_contract(case: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    template = case.get("output_contract")
    contract: dict[str, Any]
    if isinstance(template, dict):
        contract = json.loads(json.dumps(template, ensure_ascii=False))
    else:
        contract = {}
    contract["case_id"] = payload.get("case_id") or "draft: case_id not provided"
    contract["result"] = payload.get("result")
    contract["evidence"] = payload.get("evidence")
    contract["status"] = "draft: filled after pipeline status is set"
    contract["uncertainties"] = payload.get("uncertainties")
    payload["output_contract"] = contract
    # status is finalized in main(); refresh after return by rewriting below
    return payload


if __name__ == "__main__":
    raise SystemExit(main())
