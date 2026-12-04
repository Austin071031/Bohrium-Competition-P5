#!/usr/bin/env python3
"""One-shot Harbor entrypoint for literature study-quality / source-bound search.

Pipeline (five duties, one command):
  1. classify inputs that are actually present
  2. bounded mechanical repair (path normalize, text extract, locators)
  3. delivery verification
  4. contract prefill (no FILL placeholders)
  5. write /app/output/result.json

Does not invent missing papers or remote hits. Quality grades come only from
a locatable sentence, or are an explicit abstention.

Harbor defaults (no flags when installed at /skills/weekly-skill):

  python3 /skills/weekly-skill/scripts/run.py
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

CONTENT_FIELDS = ("检索结果", "证据记录", "状态说明")
APPRAISAL_KEYS = ("评价表", "质量评价", "偏倚风险", "分级", "质量维度")


def _load_appraiser() -> Any:
    try:
        import appraise
    except Exception as exc:  # noqa: BLE001 — keep the skeleton result if the grader module fails
        return exc
    return appraise


def _quality_summary(appraisal: dict[str, Any]) -> dict[str, Any]:
    return {
        "study_type": appraisal.get("study_type"),
        "overall_level": (appraisal.get("overall") or {}).get("level"),
        "human_review_item_count": appraisal.get("human_review_item_count"),
        "resolved_without_review_count": len(appraisal.get("resolved_without_review") or []),
    }


def _appraisal_for_key(key: str, appraisals: list[dict[str, Any]], scale: dict[str, Any]) -> Any:
    if key == "偏倚风险":
        return [
            {
                "doc_id": item["doc_id"],
                "overall": item["overall"],
                "rows": [row for row in item["rows"] if row.get("family") == "bias_risk"],
            }
            for item in appraisals
        ]
    if key == "分级":
        return [{"doc_id": item["doc_id"], "overall": item["overall"]} for item in appraisals]
    return {"scale": scale, "documents": appraisals}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _extract_pdf(path: Path) -> tuple[str, str | None]:
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return "", "pdftotext_missing"
    if proc.returncode != 0:
        err = (proc.stderr or "").strip() or f"pdftotext_exit_{proc.returncode}"
        return (proc.stdout or ""), err
    return proc.stdout or "", None


def _resolve(raw: str, roots: list[Path]) -> Path | None:
    candidate = Path(raw)
    if candidate.is_absolute() and candidate.exists() and candidate.is_file():
        return candidate
    for root in roots:
        found = (root / raw).resolve()
        if found.exists() and found.is_file():
            return found
    return None


def _iter_strings(obj: Any):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_strings(v)


def _looks_like_path(s: str) -> bool:
    if not s or len(s) > 512 or "\n" in s:
        return False
    lower = s.lower()
    if lower.endswith((".pdf", ".md", ".txt", ".json", ".html", ".xml", ".csv")):
        return True
    if "/" in s or s.startswith("./"):
        return True
    return False


def _discover_files(case: dict[str, Any], case_path: Path, input_root: Path) -> list[Path]:
    roots = [input_root, case_path.parent, Path.cwd()]
    found: list[Path] = []
    seen: set[Path] = set()

    def add(path: Path | None) -> None:
        if path is None:
            return
        path = path.resolve()
        if path in seen or not path.is_file():
            return
        if path.name in {"case.json", "task.md"}:
            return
        seen.add(path)
        found.append(path)

    for raw in _iter_strings(case):
        if _looks_like_path(raw):
            add(_resolve(raw, roots))

    if not found:
        for pattern in ("*.pdf", "*.md", "*.txt", "*.html"):
            for path in sorted(input_root.rglob(pattern)):
                if path.name == "task.md":
                    continue
                add(path)
    return found


def _title_of(text: str, path: Path) -> str:
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        s = re.sub(r"^#+\s*", "", s).strip()
        if s:
            return s[:240]
    return path.stem


def _snippets(path: Path, text: str, limit: int = 8) -> list[dict[str, Any]]:
    cues = (
        r"\bmethods?\b",
        r"\bresults?\b",
        r"\bstatisti",
        r"\bsample size\b",
        r"\brandom",
        r"\bconfidence interval\b",
        r"\b95%\s*ci\b",
        r"\bp\s*=\s*",
        r"\bn\s*=\s*\d+",
        r"偏倚",
        r"样本量",
        r"随机",
        r"方法",
        r"结果",
    )
    pat = re.compile("|".join(cues), re.I)
    out: list[dict[str, Any]] = []
    for i, line in enumerate(text.splitlines(), start=1):
        if pat.search(line):
            quote = line.strip()
            if not quote:
                continue
            out.append(
                {
                    "locator": f"{path.name}:{i}",
                    "path": str(path),
                    "quote": quote[:500],
                }
            )
            if len(out) >= limit:
                break
    if not out:
        for i, line in enumerate(text.splitlines(), start=1):
            quote = line.strip()
            if quote:
                out.append(
                    {
                        "locator": f"{path.name}:{i}",
                        "path": str(path),
                        "quote": quote[:500],
                    }
                )
                break
    return out


def classify(case_path: Path, input_root: Path, task_path: Path) -> dict[str, Any]:
    record: dict[str, Any] = {
        "case_present": case_path.is_file(),
        "task_present": task_path.is_file(),
        "case_parse_error": None,
        "materials": [],
        "missing_named_paths": [],
        "kind": "no_case",
    }
    if not case_path.is_file():
        return record
    try:
        case = _load_json(case_path)
        record["case"] = case
    except Exception as exc:  # noqa: BLE001 — surface parse errors honestly
        record["case_parse_error"] = f"{type(exc).__name__}: {exc}"
        record["kind"] = "bad_case"
        return record

    roots = [input_root, case_path.parent, Path.cwd()]
    for raw in _iter_strings(case):
        if _looks_like_path(raw) and _resolve(raw, roots) is None:
            if Path(raw).name not in {"case.json", "task.md"}:
                record["missing_named_paths"].append(raw)

    materials = []
    for path in _discover_files(case if isinstance(case, dict) else {}, case_path, input_root):
        item = {"path": str(path), "name": path.name, "suffix": path.suffix.lower(), "bytes": path.stat().st_size}
        if path.suffix.lower() == ".pdf":
            text, err = _extract_pdf(path)
            item["extract_error"] = err
            item["text"] = text
        else:
            try:
                item["text"] = _read_text(path)
                item["extract_error"] = None
            except Exception as exc:  # noqa: BLE001
                item["text"] = ""
                item["extract_error"] = f"{type(exc).__name__}: {exc}"
        materials.append(item)
    record["materials"] = materials

    if not materials:
        record["kind"] = "no_materials"
    elif any(m.get("text") for m in materials):
        record["kind"] = "partial" if (record["missing_named_paths"] or any(not m.get("text") for m in materials)) else "ready"
    else:
        record["kind"] = "unreadable_materials"
    return record


def repair(record: dict[str, Any], task_path: Path) -> dict[str, Any]:
    task_text = _read_text(task_path) if task_path.is_file() else ""
    case = record.get("case") if isinstance(record.get("case"), dict) else {}
    case_id = case.get("case_id") or case.get("id") or ""
    if not isinstance(case_id, str):
        case_id = str(case_id) if case_id is not None else ""

    candidates: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    limits: list[str] = []
    uncertainty: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []
    appraisals: list[dict[str, Any]] = []
    appraiser = _load_appraiser()
    scale: dict[str, Any] = {}
    if isinstance(appraiser, Exception):
        limits.append(f"appraisal module unavailable: {type(appraiser).__name__}: {appraiser}")
    else:
        scale = appraiser.SCALE

    if record.get("case_parse_error"):
        limits.append(record["case_parse_error"])
    if not record.get("case_present"):
        limits.append("case.json not found")
    if not record.get("task_present"):
        limits.append("task.md not found")
        uncertainty.append({"item": "task", "code": "missing_task", "reason": "task.md was not present", "needs_human": False})

    for raw in record.get("missing_named_paths") or []:
        limits.append(f"named path not found: {raw}")

    for mat in record.get("materials") or []:
        path = Path(mat["path"])
        text = mat.get("text") or ""
        err = mat.get("extract_error")
        if err:
            limits.append(f"{path.name}: {err}")
        if not text.strip():
            uncertainty.append(
                {
                    "item": path.name,
                    "code": "no_text",
                    "reason": err or "file had no extractable text; no content was invented",
                    "needs_human": True,
                }
            )
            candidate = {
                "doc_id": path.name,
                "path": str(path),
                "title": path.stem,
                "kept": False,
                "reason": "no extractable text",
                "metadata": {"bytes": mat.get("bytes"), "suffix": mat.get("suffix")},
                "source": {"locator": path.name, "path": str(path)},
            }
            if not isinstance(appraiser, Exception):
                appraisal = appraiser.appraise_text(path.name, "")
                candidate["quality"] = _quality_summary(appraisal)
                appraisals.append(appraisal)
            candidates.append(candidate)
            continue
        work_copy = Path("extracted") / f"{path.name}.txt"
        snippets = _snippets(path, text)
        documents = [{"doc_id": path.name, "text": text, "title": _title_of(text, path)}]
        if path.suffix.lower() == ".json" and not isinstance(appraiser, Exception):
            try:
                parsed = json.loads(text)
            except Exception:
                parsed = None
            records = appraiser.records_from_json(parsed) if parsed is not None else None
            if records:
                documents = []
                for index, record in enumerate(records, start=1):
                    title = record.get("title") if isinstance(record.get("title"), str) else f"{path.stem}-{index}"
                    documents.append(
                        {
                            "doc_id": f"{path.name}#{index}",
                            "text": appraiser.record_text(record),
                            "title": title,
                        }
                    )
        for document in documents:
            doc_snippets = snippets if document["doc_id"] == path.name else _snippets(path, document["text"])
            candidate = {
                "doc_id": document["doc_id"],
                "path": str(path),
                "title": document["title"],
                "kept": bool(document["text"].strip()),
                "reason": "local input file with extractable text" if document["text"].strip() else "record had no text",
                "metadata": {
                    "bytes": mat.get("bytes"),
                    "suffix": mat.get("suffix"),
                    "line_count": len(document["text"].splitlines()),
                },
                "source": doc_snippets[0] if doc_snippets else {"locator": f"{path.name}:1", "path": str(path)},
            }
            if not isinstance(appraiser, Exception):
                appraisal = appraiser.appraise_text(document["doc_id"], document["text"])
                candidate["quality"] = _quality_summary(appraisal)
                appraisals.append(appraisal)
            candidates.append(candidate)
        if documents and documents[0]["doc_id"] != path.name:
            snippets = []
        for snip in snippets:
            evidence.append(
                {
                    "kind": "source_excerpt",
                    "locator": snip["locator"],
                    "path": snip["path"],
                    "quote": snip["quote"],
                    "basis": "line matches a methods/results/statistics cue, or first non-empty line",
                }
            )
        sources.append(
            {
                "source_id": path.name,
                "path": str(path),
                "locator": snippets[0]["locator"] if snippets else path.name,
                "quote": snippets[0]["quote"] if snippets else _title_of(text, path),
            }
        )
        changes.append(
            {
                "id": f"extract:{path.name}",
                "action": "extract_text",
                "before": f"raw file {path.name}",
                "after": f"{len(text)} characters at work/{work_copy}",
                "reason": "read the actual file; no pre-extracted answer layer was used",
            }
        )

    if task_text.strip():
        evidence.insert(
            0,
            {
                "kind": "task_scope",
                "locator": "task.md:1",
                "path": str(task_path) if task_path.is_file() else "task.md",
                "quote": next((ln.strip() for ln in task_text.splitlines() if ln.strip()), "")[:500],
                "basis": "first non-empty line of task.md; this is the stated scope, not a remote query",
            }
        )

    if not candidates:
        limits.append("no local candidate documents were found; no literature was fabricated")

    return {
        "case_id": case_id,
        "case": case,
        "task_text": task_text,
        "candidates": candidates,
        "evidence": evidence,
        "sources": sources,
        "limits": limits,
        "uncertainty": uncertainty,
        "change_records": changes,
        "kind": record.get("kind"),
        "appraisals": appraisals,
        "scale": scale,
    }


def _status_for(repaired: dict[str, Any]) -> tuple[str, str]:
    kind = repaired.get("kind")
    kept = [c for c in repaired["candidates"] if c.get("kept")]
    if kind in {"no_case", "bad_case"}:
        return "refused", "case.json is missing or not valid JSON; result is an honest refusal"
    if not kept:
        return "partial", "no local document text was available; no papers were invented"
    if repaired["limits"] or repaired["uncertainty"]:
        return "partial", "main result written from local files; limits and missing items are listed"
    return "success", "local documents were read and contract fields were prefilled"


def verify(payload: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    if "case_id" not in payload:
        problems.append("missing case_id")
    if "output_contract" not in payload or not isinstance(payload["output_contract"], dict):
        problems.append("missing output_contract object")
    for key in CONTENT_FIELDS:
        if key not in payload:
            problems.append(f"missing top-level field {key}")
        oc = payload.get("output_contract")
        if isinstance(oc, dict) and key not in oc:
            problems.append(f"missing output_contract field {key}")
    if payload.get("outcome") == "FILL" or "FILL" in json.dumps(payload, ensure_ascii=False):
        problems.append("PLACEHOLDER/FILL present")
    return problems


def prefill(repaired: dict[str, Any]) -> dict[str, Any]:
    status, reason = _status_for(repaired)
    outcome = "complete" if status == "success" else "partial" if status == "partial" else "refused"
    search_results = {
        "candidates": repaired["candidates"],
        "ranking_or_filter": [
            {
                "doc_id": c.get("doc_id"),
                "kept": c.get("kept"),
                "reason": c.get("reason"),
                "overall_level": (c.get("quality") or {}).get("overall_level"),
            }
            for c in repaired["candidates"]
        ],
        "quality_by_doc": [
            {
                "doc_id": item.get("doc_id"),
                "study_type": item.get("study_type"),
                "overall_level": (item.get("overall") or {}).get("level"),
                "overall_threshold": (item.get("overall") or {}).get("threshold"),
                "from_items": (item.get("overall") or {}).get("from_items"),
                "human_review_item_count": item.get("human_review_item_count"),
            }
            for item in repaired.get("appraisals") or []
        ],
        "note": "Only local input files are listed. No remote search was performed and no missing papers were invented. Grades in 证据记录.appraisal follow a file:line quote or an explicit abstention.",
    }
    evidence_record = {
        "query_or_scope": {
            "from": "task.md" if repaired.get("task_text") else "case.json",
            "text": next((ln.strip() for ln in (repaired.get("task_text") or "").splitlines() if ln.strip()), "")
            or "no task.md scope line",
        },
        "items": repaired["evidence"],
        "appraisal": repaired.get("appraisals") or [],
        "scale": repaired.get("scale") or {},
        "review_note": "Each excerpt and each appraisal row has a file:line locator. review_queue is the list a second reader still opens; resolved_without_review items already quote the sentence.",
    }
    appraisals = repaired.get("appraisals") or []
    status_notes = {
        "empty_results": not any(c.get("kept") for c in repaired["candidates"]),
        "conflicts": [conflict for item in appraisals for conflict in item.get("conflicts") or []],
        "appraisal_exceptions": {
            "full_text_unavailable": any(item.get("exceptions", {}).get("full_text_unavailable") for item in appraisals),
            "abstract_only": any(item.get("exceptions", {}).get("abstract_only") for item in appraisals),
            "figure_or_table_unparsed": any(item.get("exceptions", {}).get("figure_or_table_unparsed") for item in appraisals),
            "preprint": any(item.get("exceptions", {}).get("preprint") for item in appraisals),
            "missing_key_evidence": {
                item.get("doc_id"): item.get("exceptions", {}).get("missing_key_evidence") or []
                for item in appraisals
            },
        },
        "permission_or_interface": [x for x in repaired["limits"] if "pdftotext" in x or "permission" in x.lower()],
        "completed": ["wrote result.json", "prefilled output_contract fields", "wrote dimension-judgment-evidence-grade rows"],
        "not_completed": repaired["limits"],
        "honesty": "A grade is tied to a file:line quote or marked 证据不足 or 不可评价. Silence is not graded as low risk. No remote paper was invented.",
    }

    known = {
        "检索结果": search_results,
        "证据记录": evidence_record,
        "状态说明": status_notes,
    }

    case = repaired.get("case") if isinstance(repaired.get("case"), dict) else {}
    raw_contract = case.get("output_contract")
    contract_keys: list[str] = list(CONTENT_FIELDS)
    if isinstance(raw_contract, dict):
        for key in raw_contract:
            if key not in contract_keys and key != "case_id":
                contract_keys.append(key)
    elif isinstance(raw_contract, list):
        for key in raw_contract:
            if isinstance(key, str) and key not in contract_keys and key != "case_id":
                contract_keys.append(key)

    output_contract: dict[str, Any] = {}
    uncertainty = list(repaired["uncertainty"])
    for key in contract_keys:
        if key in known:
            output_contract[key] = known[key]
            continue
        if key in APPRAISAL_KEYS and appraisals:
            output_contract[key] = _appraisal_for_key(key, appraisals, repaired.get("scale") or {})
            continue
        existing = raw_contract.get(key) if isinstance(raw_contract, dict) else None
        if existing not in (None, "", [], {}):
            output_contract[key] = existing
            uncertainty.append(
                {
                    "item": key,
                    "code": "copied_from_case_draft",
                    "reason": "value came from case.json output_contract and is marked draft; it was not independently computed",
                    "needs_human": True,
                    "draft": True,
                }
            )
        else:
            output_contract[key] = {
                "draft": True,
                "value": None,
                "reason": "output_contract named this field; no locatable local value was computed. Not filled with invented data.",
            }
            uncertainty.append(
                {
                    "item": key,
                    "code": "unmapped_contract_field",
                    "reason": "output_contract named this field; no derived value",
                    "needs_human": False,
                    "draft": True,
                }
            )

    payload: dict[str, Any] = {
        "case_id": repaired.get("case_id") or "",
        "status": status,
        "status_reason": reason,
        "outcome": outcome,
        "sources": repaired["sources"],
        "uncertainty": uncertainty,
        "change_records": repaired["change_records"],
        "limits": repaired["limits"],
        "output_contract": output_contract,
    }
    for key, value in output_contract.items():
        payload.setdefault(key, value)
    return payload


def run(case: Path, input_root: Path, work: Path, output: Path) -> dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    task_path = input_root / "task.md"
    if not task_path.is_file() and (case.parent / "task.md").is_file():
        task_path = case.parent / "task.md"
    record = classify(case, input_root, task_path)
    _write_json(work / "classify.json", {k: v for k, v in record.items() if k != "case"})
    repaired = repair(record, task_path)
    _write_json(
        work / "repair.json",
        {k: v for k, v in repaired.items() if k not in {"case", "task_text"}},
    )
    # Persist extracted text for review, not as a pre-extracted answer layer in the package.
    for mat in record.get("materials") or []:
        text = mat.get("text") or ""
        if not text:
            continue
        dest = work / "extracted" / f"{Path(mat['path']).name}.txt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
    payload = prefill(repaired)
    problems = verify(payload)
    if problems:
        payload["status"] = "partial" if payload.get("status") != "refused" else payload["status"]
        payload["outcome"] = "partial" if payload["status"] != "refused" else "refused"
        payload.setdefault("limits", []).extend(problems)
        payload["status_reason"] = (payload.get("status_reason") or "") + "; verify: " + "; ".join(problems)
    _write_json(output, payload)
    _write_json(work / "result.preview.json", payload)
    return payload


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Write contract-shaped result.json from local Harbor inputs.")
    p.add_argument("--case", type=Path, default=Path("/input/case.json"))
    p.add_argument("--input-root", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output/result.json"))
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        payload = run(args.case, args.input_root, args.work, args.output)
    except Exception as exc:  # noqa: BLE001 — always land a result.json
        fallback = {
            "case_id": "",
            "status": "refused",
            "status_reason": f"{type(exc).__name__}: {exc}",
            "outcome": "refused",
            "sources": [],
            "uncertainty": [],
            "change_records": [],
            "limits": [f"{type(exc).__name__}: {exc}"],
            "output_contract": {
                "检索结果": {"candidates": [], "note": "run failed before candidates could be listed"},
                "证据记录": {"items": [], "review_note": "run failed"},
                "状态说明": {"empty_results": True, "not_completed": [f"{type(exc).__name__}: {exc}"]},
            },
            "检索结果": {"candidates": [], "note": "run failed before candidates could be listed"},
            "证据记录": {"items": [], "review_note": "run failed"},
            "状态说明": {"empty_results": True, "not_completed": [f"{type(exc).__name__}: {exc}"]},
        }
        try:
            cid = _load_json(args.case).get("case_id")
            if cid:
                fallback["case_id"] = cid
        except Exception:
            pass
        _write_json(args.output, fallback)
        print(f"wrote fallback {args.output}: {exc}", file=sys.stderr)
        return 0
    print(f"wrote {args.output} status={payload.get('status')} case_id={payload.get('case_id')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
