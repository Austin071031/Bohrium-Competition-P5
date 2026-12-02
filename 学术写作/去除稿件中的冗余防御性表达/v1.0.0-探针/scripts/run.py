#!/usr/bin/env python3
"""Land a complete discussion and prefill result.json. Skeleton only; no rhetorical cleanup."""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

CONTENT_FIELDS = ("case_id", "result", "evidence", "status", "uncertainties")
MANUSCRIPT_HINTS = ("manuscript", "draft", "discussion", "original", "原文", "原稿", "讨论")
RECORD_HINTS = ("research_record", "study_record", "record", "protocol", "研究记录")
EDITORIAL_HINTS = ("editorial", "requirements", "editor", "instruction", "编辑")
SKIP_SUFFIX = {".py", ".pyc", ".zip"}


def ev() -> str:
    return f"{Path(__file__).name}:{_line()}"


def _line() -> int:
    import inspect

    return inspect.currentframe().f_back.f_back.f_lineno  # type: ignore[union-attr]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Remove-defensive-wording probe skeleton")
    p.add_argument("--input", type=Path, default=Path("/input"))
    p.add_argument("--work", type=Path, default=Path("/app/work"))
    p.add_argument("--output", type=Path, default=Path("/app/output"))
    return p.parse_args()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None, list[str]]:
    notes: list[str] = []
    for name in ("case.json", "input.json"):
        path = input_dir / name
        if path.is_file():
            try:
                data = json.loads(read_text(path))
            except json.JSONDecodeError as exc:
                notes.append(f"{path.name} is not valid JSON: {exc}")
                return {}, path, notes
            if isinstance(data, dict):
                return data, path, notes
            notes.append(f"{path.name} root is {type(data).__name__}, expected object")
            return {}, path, notes
    notes.append("no case.json or input.json under the input directory")
    return {}, None, notes


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return "unknown"


def looks_like_path(value: str) -> bool:
    if not value or len(value) > 512 or "\n" in value:
        return False
    return "/" in value or value.endswith((".md", ".txt", ".json", ".docx", ".pdf"))


def resolve(input_dir: Path, raw: str) -> Path | None:
    cand = Path(raw)
    options = [cand, input_dir / raw]
    if not cand.is_absolute():
        options.append(input_dir / "materials" / raw)
        options.append(Path("/input") / raw)
    for path in options:
        if path.is_file():
            return path
    return None


def extract_docx(path: Path) -> tuple[str, str | None]:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        return "", f"{path.name}: {exc}"
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    root = ET.fromstring(xml)
    lines: list[str] = []
    for para in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        texts = [t.text or "" for t in para.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")]
        line = "".join(texts).strip()
        if line:
            lines.append(line)
    _ = ns
    return "\n".join(lines), None


def extract_pdf(path: Path, work: Path) -> tuple[str, str | None]:
    import shutil
    import subprocess

    bin_path = shutil.which("pdftotext")
    if not bin_path:
        return "", f"{path.name}: pdftotext not available"
    out = work / (path.stem + ".pdftotext.txt")
    try:
        subprocess.run([bin_path, "-layout", str(path), str(out)], check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        return "", f"{path.name}: pdftotext failed: {exc}"
    if out.is_file():
        return read_text(out), None
    return "", f"{path.name}: pdftotext wrote no text"


def load_file_text(path: Path, work: Path) -> tuple[str, str | None]:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return extract_docx(path)
    if suffix == ".pdf":
        return extract_pdf(path, work)
    if suffix == ".json":
        try:
            data = json.loads(read_text(path))
        except json.JSONDecodeError as exc:
            return "", f"{path.name}: {exc}"
        if isinstance(data, str):
            return data, None
        if isinstance(data, dict):
            for key in ("text", "manuscript", "discussion", "draft", "content"):
                val = data.get(key)
                if isinstance(val, str) and val.strip():
                    return val, None
        return json.dumps(data, ensure_ascii=False, indent=2), None
    return read_text(path), None


def walk_named_paths(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, str) and looks_like_path(value):
        found.append(value)
    elif isinstance(value, dict):
        for key in ("path", "file", "manuscript", "draft", "discussion", "research_record", "editorial_requirements", "materials"):
            if key in value:
                found.extend(walk_named_paths(value[key]))
        for val in value.values():
            if isinstance(val, (dict, list)):
                found.extend(walk_named_paths(val))
    elif isinstance(value, list):
        for item in value:
            found.extend(walk_named_paths(item))
    return found


def hint_role(name: str) -> str:
    lower = name.lower()
    for token in RECORD_HINTS:
        if token in lower:
            return "research_record"
    for token in EDITORIAL_HINTS:
        if token in lower:
            return "editorial"
    for token in MANUSCRIPT_HINTS:
        if token in lower:
            return "manuscript"
    return "other"


def collect_inputs(
    case: dict[str, Any], input_dir: Path, work: Path
) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    notes: list[str] = []
    buckets: dict[str, list[dict[str, Any]]] = {
        "manuscript": [],
        "research_record": [],
        "editorial": [],
        "other": [],
    }
    seen: set[Path] = set()

    def add(path: Path, role: str) -> None:
        resolved = path.resolve()
        if resolved in seen or not path.is_file():
            return
        if path.suffix.lower() in SKIP_SUFFIX or path.name.startswith("."):
            return
        text, err = load_file_text(path, work)
        if err:
            notes.append(err)
        seen.add(resolved)
        rel = str(path)
        try:
            rel = str(path.relative_to(input_dir))
        except ValueError:
            pass
        buckets[role].append({"path": path, "rel": rel, "text": text or ""})

    for key, role in (
        ("manuscript", "manuscript"),
        ("manuscript_path", "manuscript"),
        ("draft", "manuscript"),
        ("discussion", "manuscript"),
        ("source_text", "manuscript"),
        ("research_record", "research_record"),
        ("study_record", "research_record"),
        ("editorial_requirements", "editorial"),
        ("editorial", "editorial"),
        ("requirements", "editorial"),
    ):
        val = case.get(key)
        if isinstance(val, str) and looks_like_path(val):
            path = resolve(input_dir, val)
            if path:
                add(path, role)
        elif isinstance(val, str) and val.strip() and not looks_like_path(val):
            buckets[role].append({"path": None, "rel": f"case.json:{key}", "text": val})

    for raw in walk_named_paths(case.get("materials") or case.get("files") or case.get("inputs")):
        path = resolve(input_dir, raw)
        if path:
            add(path, hint_role(path.name))

    roots = [input_dir]
    materials_dir = input_dir / "materials"
    if materials_dir.is_dir():
        roots.append(materials_dir)
    for root in roots:
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if path.name in {"case.json", "input.json", "task.md"}:
                continue
            add(path, hint_role(path.name))

    # If no manuscript file was named, promote a leftover text file or inline text.
    if not buckets["manuscript"]:
        inline = None
        for key in ("text", "body", "content"):
            val = case.get(key)
            if isinstance(val, str) and val.strip() and not looks_like_path(val):
                inline = val
                buckets["manuscript"].append({"path": None, "rel": f"case.json:{key}", "text": val})
                break
        if inline is None:
            leftovers = [item for item in buckets["other"] if item["text"].strip()]
            if len(leftovers) == 1:
                item = leftovers[0]
                buckets["manuscript"].append(item)
                buckets["other"].remove(item)
                notes.append(f"promoted {item['rel']} as the only leftover text file to manuscript")
    return buckets, notes


def normalize_ws(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    # Keep paragraph breaks; collapse extra blank lines to one.
    out: list[str] = []
    blank = False
    for line in lines:
        if line.strip() == "":
            if not blank and out:
                out.append("")
            blank = True
        else:
            out.append(line)
            blank = False
    return "\n".join(out).strip() + ("\n" if text.strip() else "")


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def write_numbered(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = text.split("\n")
    path.write_text("\n".join(lines) + ("\n" if text and not text.endswith("\n") else ""), encoding="utf-8")


def locator(rel: str, line: int) -> str:
    return f"{rel}:{line}"


def first_line_of(text: str, snippet: str) -> int:
    for i, line in enumerate(text.split("\n"), start=1):
        if snippet[:80] in line or line.strip() and line.strip() in snippet:
            return i
    return 1


def classify_sentences(
    manuscript: str, record_text: str, source_rel: str
) -> list[dict[str, Any]]:
    record_lower = record_text.lower()
    rows: list[dict[str, Any]] = []
    for sent in split_sentences(manuscript):
        grounded = bool(record_text) and (
            sent.lower() in record_lower or any(
                token.lower() in record_lower
                for token in re.findall(r"\d+(?:\.\d+)?(?:\s*m|\s*%|)|CI|RR|non-?random|未随机|阴性", sent)
                if token
            )
        )
        rows.append(
            {
                "sentence": sent,
                "locator": locator(source_rel, first_line_of(manuscript, sent)),
                "label": "grounded_in_record" if grounded else "manuscript_only",
            }
        )
    return rows


def prefill_contract(payload: dict[str, Any], case: dict[str, Any]) -> None:
    contract = case.get("output_contract")
    if contract is None:
        payload["output_contract"] = {field: payload.get(field) for field in CONTENT_FIELDS}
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
            if key in payload:
                filled[key] = payload[key]
            else:
                filled[key] = {
                    "draft": True,
                    "observed": "not determined; case template was "
                    + json.dumps(val, ensure_ascii=False)[:500],
                }
        payload["output_contract"] = filled
        for key, val in filled.items():
            payload.setdefault(key, val)
        return
    payload["output_contract"] = {
        "draft": True,
        "observed": f"unsupported output_contract type: {type(contract).__name__}",
    }


def main() -> int:
    args = parse_args()
    input_dir: Path = args.input
    work: Path = args.work
    output: Path = args.output
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    uncertainties: list[dict[str, str]] = []
    case, case_path, load_notes = load_case(input_dir)
    for note in load_notes:
        uncertainties.append({"item": "case.json", "reason": note})

    case_id = case_id_of(case)
    task_path = input_dir / "task.md"
    task_text = read_text(task_path) if task_path.is_file() else ""

    buckets, collect_notes = collect_inputs(case, input_dir, work)
    for note in collect_notes:
        uncertainties.append({"item": "materials", "reason": note})

    manuscripts = [item for item in buckets["manuscript"] if item["text"].strip()]
    records = [item for item in buckets["research_record"] if item["text"].strip()]
    editorials = [item for item in buckets["editorial"] if item["text"].strip()]

    outcome = "partial"
    status = "部分完成"
    status_reason = (
        "This skeleton lands the complete discussion after whitespace normalization only; "
        "it does not remove unfounded doubts or empty caveats."
    )
    source_text = ""
    source_rel = "materials/manuscript"
    if not manuscripts:
        outcome = "failed"
        status = "失败"
        status_reason = "No manuscript text was found under case.json or /input/materials."
        uncertainties.append({"item": "manuscript", "reason": status_reason})
        revised = ""
    else:
        if len(manuscripts) > 1:
            uncertainties.append(
                {
                    "item": "manuscript",
                    "reason": "multiple manuscript candidates; used " + manuscripts[0]["rel"],
                }
            )
        source = manuscripts[0]
        source_text = source["text"]
        source_rel = source["rel"]
        revised = normalize_ws(source_text)
        if not records:
            uncertainties.append({"item": "research_record", "reason": "no research record text found"})
        if not editorials:
            uncertainties.append(
                {"item": "editorial_requirements", "reason": "no editorial requirements text found"}
            )

    source_dump = work / "source_discussion.txt"
    write_numbered(source_dump, source_text)
    record_text = "\n".join(item["text"] for item in records)
    classes = classify_sentences(source_text, record_text, "source_discussion.txt") if source_text else []
    write_json(
        work / "classifications.json",
        {
            "case_id": case_id,
            "manuscript": source_rel,
            "research_records": [item["rel"] for item in records],
            "editorial_requirements": [item["rel"] for item in editorials],
            "task_present": bool(task_text),
            "sentences": classes,
            "notes": collect_notes,
        },
    )

    discussion_path = output / "discussion.md"
    discussion_path.write_text(revised, encoding="utf-8")

    evidence: list[dict[str, str]] = []
    if source_text:
        evidence.append(
            {
                "change": "delivered discussion equals the source manuscript after whitespace normalization only",
                "locator": "source_discussion.txt:1",
                "basis": f"copied from {source_rel}",
                "script": ev(),
            }
        )
        for row in classes:
            if row["label"] == "grounded_in_record":
                evidence.append(
                    {
                        "change": "sentence retained (present or numerically grounded in the research record)",
                        "locator": row["locator"],
                        "basis": "research record overlap",
                        "script": ev(),
                    }
                )
    if outcome == "failed":
        evidence.append(
            {
                "change": "no revised discussion could be written",
                "locator": (case_path.name + ":1") if case_path else "case.json:1",
                "basis": status_reason,
                "script": ev(),
            }
        )

    delivery_errors: list[str] = []
    if outcome != "failed" and not revised.strip():
        delivery_errors.append("revised discussion is empty")
        outcome = "failed"
        status = "失败"
        status_reason = "Revised discussion is empty after reading the manuscript."
    if outcome == "failed":
        uncertainties.append({"item": "delivery", "reason": status_reason})

    result_obj = {"text": revised}
    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": result_obj,
        "evidence": evidence,
        "status": status,
        "status_reason": status_reason,
        "outcome": outcome,
        "uncertainties": uncertainties,
        "delivery_errors": delivery_errors,
    }
    prefill_contract(payload, case)
    # Guarantee content-named fields remain at the top level even after contract merge.
    payload["case_id"] = case_id
    payload["result"] = result_obj
    payload["evidence"] = evidence
    payload["status"] = status
    payload["uncertainties"] = uncertainties

    result_path = output / "result.json"
    write_json(result_path, payload)

    # Delivery check after write.
    try:
        loaded = json.loads(read_text(result_path))
    except (OSError, json.JSONDecodeError) as exc:
        # Last resort: still try to leave a parseable file.
        write_json(
            result_path,
            {
                "case_id": case_id,
                "result": {"text": revised},
                "evidence": evidence,
                "status": "失败",
                "uncertainties": [{"item": "result.json", "reason": f"rewrite after parse failure: {exc}"}],
                "outcome": "failed",
                "output_contract": {"draft": True, "observed": f"rewrite after parse failure: {exc}"},
            },
        )
        return 0
    missing = [field for field in CONTENT_FIELDS if field not in loaded]
    if missing:
        loaded.setdefault("uncertainties", []).append(
            {"item": "result.json", "reason": "missing fields after write: " + ", ".join(missing)}
        )
        write_json(result_path, loaded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
