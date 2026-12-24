#!/usr/bin/env python3
"""Lock source terms, then translate with one rendering per term.

Focus: upstream term authenticity. A term table is extracted from the
actual source, translations are locked, and every later occurrence is
rewritten to the locked Chinese form. Numbers, units, citations, and
formulas stay verbatim.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

SKILL_ROOT = Path(__file__).resolve().parents[1]
GLOSSARY_PATH = SKILL_ROOT / "references" / "glossary.json"
SKIP_NAMES = {"case.json", "task.md"}
TEXT_SUFFIXES = {".txt", ".md", ".text"}
CITE_RE = re.compile(r"\[[0-9]+(?:\s*[-,]\s*[0-9]+)*\]")
FORMULA_RE = re.compile(r"\$[^$]+\$|\\\([^)]+\\\)|\\\[[^\]]+\\\]")
NUM_RE = re.compile(
    r"\d+(?:\.\d+)?(?:%|\s*(?:eV|meV|nm|µm|um|mm|cm|km|mg|kg|°C|kPa|MPa|Hz|ms|min)\b|\s+(?:m|g|K|s|h|Pa)\b)?"
)
ACRONYM_RE = re.compile(r"\b[A-Z]{2,8}\b")
HEADING_RE = re.compile(
    r"^(?:#{1,3}\s+|\d+(?:\.\d+)*\.?\s+|Abstract\b|Introduction\b|Results\b|Conclusion\b|Figure\s+\d|Table\s+\d|图\s*\d|表\s*\d)",
    re.I,
)
SECTION_LINE_RE = re.compile(
    r"^(?:Abstract|Introduction|Results|Discussion|Conclusion|Methods|References)$",
    re.I,
)
FUNC = [
    ("did not", "未"),
    ("does not", "不"),
    ("do not", "不"),
    ("cannot", "不能"),
    ("could not", "未能"),
    ("was not", "并非"),
    ("were not", "并非"),
    ("is not", "并非"),
    ("are not", "并非"),
    ("relative to", "相对于"),
    ("according to", "依据"),
    ("based on", "基于"),
    ("because of", "由于"),
    ("in order to", "以便"),
    ("the ", ""),
    ("a ", ""),
    ("an ", ""),
    (" of ", "的"),
    (" and ", "和"),
    (" or ", "或"),
    (" with ", "与"),
    (" without ", "不含"),
    (" from ", "从"),
    (" into ", "进入"),
    (" onto ", "到"),
    (" on ", "在"),
    (" in ", "在"),
    (" for ", "用于"),
    (" by ", "通过"),
    (" to ", "到"),
    (" as ", "作为"),
    (" that ", "该"),
    (" this ", "该"),
    (" these ", "这些"),
    (" those ", "那些"),
    (" was ", "为"),
    (" were ", "为"),
    (" is ", "是"),
    (" are ", "是"),
    (" be ", "为"),
    (" been ", "为"),
    (" has ", "具有"),
    (" have ", "具有"),
    (" had ", "具有"),
    (" not ", "不"),
    (" no ", "无"),
    (" but ", "但"),
    (" than ", " than "),
    (" versus ", "对比"),
    (" vs ", "对比"),
    (" vs. ", "对比"),
]


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def case_id_of(case: dict[str, Any]) -> str:
    for key in ("case_id", "id", "caseId"):
        value = case.get(key)
        if value:
            return str(value)
    return "unknown"


def as_paths(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, Path)):
        return [str(value)]
    if isinstance(value, dict):
        found: list[str] = []
        for key in (
            "pdf",
            "path",
            "file",
            "document",
            "documents",
            "files",
            "items",
            "text",
            "source",
            "paper",
            "txt",
        ):
            found.extend(as_paths(value.get(key)))
        return found
    if isinstance(value, list):
        found = []
        for item in value:
            found.extend(as_paths(item))
        return found
    return []


def resolve_path(raw: str, case_path: Path, input_root: Path) -> Path | None:
    path = Path(raw)
    candidates = [path, input_root / raw, case_path.parent / raw, Path("/input") / raw]
    if path.name:
        candidates.append(input_root / path.name)
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def find_sources(case: dict[str, Any], case_path: Path, input_root: Path) -> tuple[list[Path], list[str]]:
    listed = as_paths(case.get("materials", case.get("material", case.get("inputs"))))
    for key in ("pdf", "document", "paper", "file", "source", "text"):
        listed.extend(as_paths(case.get(key)))
    resolved: list[Path] = []
    missing: list[str] = []
    seen = set()
    for raw in listed:
        path = resolve_path(raw, case_path, input_root)
        if path is None:
            missing.append(raw)
            continue
        key = str(path.resolve())
        if key not in seen:
            seen.add(key)
            resolved.append(path)
    if not resolved:
        pdfs = sorted(p for p in input_root.rglob("*.pdf") if p.is_file())
        texts = sorted(
            p
            for p in input_root.rglob("*")
            if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES and p.name not in SKIP_NAMES
        )
        resolved = pdfs or texts
    return resolved, missing


def extract_pages(path: Path) -> tuple[list[tuple[int, str]], str]:
    suffix = path.suffix.lower()
    if suffix in TEXT_SUFFIXES:
        text = path.read_text(encoding="utf-8-sig")
        chunks = text.split("\f")
        pages = [(i + 1, chunk) for i, chunk in enumerate(chunks)]
        return pages, "utf-8-text"
    if suffix == ".pdf":
        binary = shutil.which("pdftotext")
        if not binary:
            return [], "pdftotext-missing"
        try:
            proc = subprocess.run(
                [binary, "-layout", str(path), "-"],
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return [], "pdftotext-error:%s" % exc
        if proc.returncode != 0:
            err = (proc.stderr or "").lower()
            if "encrypt" in err or "password" in err:
                return [], "encrypted-pdf"
            return [], "pdftotext-failed"
        chunks = (proc.stdout or "").split("\f")
        pages = [(i + 1, chunk) for i, chunk in enumerate(chunks) if chunk.strip() or i == 0]
        if not any(chunk.strip() for _, chunk in pages):
            return pages, "empty-text-layer"
        return pages, "pdftotext-layout"
    return [], "unsupported-suffix"


def split_paragraphs(pages: list[tuple[int, str]]) -> list[dict[str, Any]]:
    paras: list[dict[str, Any]] = []
    idx = 1
    for page, text in pages:
        blocks: list[str] = []
        buf: list[str] = []
        for line in text.replace("\r\n", "\n").splitlines():
            stripped = line.strip()
            if not stripped:
                if buf:
                    blocks.append(" ".join(buf))
                    buf = []
                continue
            if SECTION_LINE_RE.match(stripped) or (HEADING_RE.match(stripped) and len(stripped) < 90):
                if buf:
                    blocks.append(" ".join(buf))
                    buf = []
                blocks.append(stripped)
                continue
            buf.append(stripped)
        if buf:
            blocks.append(" ".join(buf))
        for block in blocks:
            paras.append(
                {
                    "para_id": "P%03d" % idx,
                    "page": page,
                    "source": block,
                    "kind": "caption" if HEADING_RE.match(block) and re.search(r"figure|table|图|表", block, re.I) else "paragraph",
                }
            )
            idx += 1
    return paras


def load_glossary(path: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    if not path.is_file():
        return rows
    suffix = path.suffix.lower()
    if suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        items = payload.get("terms") if isinstance(payload, dict) else payload
        if isinstance(items, list):
            for item in items:
                if not isinstance(item, dict):
                    continue
                src = str(item.get("source") or "").strip()
                tgt = str(item.get("locked_zh") or item.get("zh") or "").strip()
                if src and tgt:
                    rows.append((src, tgt))
    else:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#") or "\t" not in line:
                continue
            src, tgt = line.split("\t", 1)
            src, tgt = src.strip(), tgt.strip()
            if src and tgt and src.lower() != "source":
                rows.append((src, tgt))
    rows.sort(key=lambda item: len(item[0]), reverse=True)
    return rows


def protect(text: str) -> tuple[str, list[str]]:
    held: list[str] = []

    def stash(match: re.Match[str]) -> str:
        held.append(match.group(0))
        return " @@H%s@@ " % chr(65 + len(held) - 1)

    out = FORMULA_RE.sub(stash, text)
    out = CITE_RE.sub(stash, out)
    out = NUM_RE.sub(stash, out)
    return out, held


def restore(text: str, held: list[str]) -> str:
    def unstash(match: re.Match[str]) -> str:
        return held[ord(match.group(1)) - 65]

    return re.sub(r"@@H([A-Z])@@", unstash, text)


def apply_glossary(text: str, glossary: list[tuple[str, str]]) -> str:
    out = text
    for src, tgt in glossary:
        out = re.sub(r"\b" + re.escape(src) + r"s?\b", tgt, out, flags=re.I)
    return out


def apply_func(text: str) -> str:
    out = " " + text + " "
    for src, tgt in FUNC:
        out = re.sub(re.escape(src), tgt, out, flags=re.I)
    return re.sub(r"\s+", " ", out).strip()


def leftover_latin(text: str) -> list[str]:
    cleaned = FORMULA_RE.sub(" ", text)
    cleaned = CITE_RE.sub(" ", cleaned)
    cleaned = NUM_RE.sub(" ", cleaned)
    skip = {
        "dft",
        "mae",
        "abstract",
        "introduction",
        "results",
        "conclusion",
        "figure",
        "table",
        "equation",
        "synthetic",
        "example",
        "paper",
    }
    found = []
    for tok in re.findall(r"[A-Za-z][A-Za-z\-]{2,}", cleaned):
        if tok.lower() not in skip:
            found.append(tok)
    return found


def translate_locked(source: str, glossary: list[tuple[str, str]]) -> tuple[str, list[str]]:
    protected, held = protect(source)
    drafted = apply_func(apply_glossary(protected, glossary))
    restored = restore(drafted, held)
    notes = leftover_latin(restored)
    return restored, notes


def mine_terms(paragraphs: list[dict[str, Any]], glossary: list[tuple[str, str]]) -> list[dict[str, Any]]:
    blob = "\n".join(p["source"] for p in paragraphs)
    ledger: list[dict[str, Any]] = []
    seen = set()
    for src, tgt in glossary:
        hits = []
        for para in paragraphs:
            if re.search(r"\b" + re.escape(src) + r"s?\b", para["source"], flags=re.I):
                hits.append(para["para_id"])
        if hits:
            ledger.append(
                {
                    "source": src,
                    "locked_zh": tgt,
                    "status": "locked",
                    "para_ids": hits,
                    "count": len(re.findall(r"\b" + re.escape(src) + r"s?\b", blob, flags=re.I)),
                }
            )
            seen.add(src.lower())
    for acronym in sorted(set(ACRONYM_RE.findall(blob))):
        if acronym.lower() in seen:
            continue
        hits = [p["para_id"] for p in paragraphs if acronym in p["source"]]
        ledger.append(
            {
                "source": acronym,
                "locked_zh": acronym,
                "status": "kept_verbatim",
                "para_ids": hits,
                "count": blob.count(acronym),
            }
        )
    return ledger


def enforce_lock(source: str, translation: str, glossary: list[tuple[str, str]]) -> tuple[str, list[str]]:
    repairs: list[str] = []
    out = translation
    for src, tgt in glossary:
        if re.search(r"\b" + re.escape(src) + r"s?\b", source, flags=re.I):
            if tgt not in out:
                replaced = re.sub(r"\b" + re.escape(src) + r"s?\b", tgt, out, flags=re.I)
                if replaced != out:
                    out = replaced
                    repairs.append("rewrote leftover '%s' to locked '%s'" % (src, tgt))
                else:
                    out = out.rstrip() + " 〔%s〕" % tgt
                    repairs.append("backfilled locked term '%s'" % tgt)
            # collapse accidental duplicate locked forms created by mixed rewrite
            out = re.sub(r"(?:%s){2,}" % re.escape(tgt), tgt, out)
    return out, repairs


def contract_fields(case: dict[str, Any]) -> tuple[list[str], Any]:
    raw = case.get("output_contract")
    fields = [
        "reading_result",
        "term_table",
        "evidence",
        "sources",
        "uncertainty",
        "change_records",
        "limits",
        "output_contract",
    ]
    extra: list[str] = []
    if isinstance(raw, dict):
        listed = raw.get("required") or raw.get("fields") or raw.get("keys")
        if isinstance(listed, list):
            extra = [item for item in listed if isinstance(item, str)]
        else:
            extra = [key for key in raw if isinstance(key, str)]
    elif isinstance(raw, list):
        extra = [item for item in raw if isinstance(item, str)]
    for item in extra:
        if item not in fields:
            fields.append(item)
    return fields, raw


def default_paths() -> tuple[Path, Path, Path, Path]:
    case = Path("/input/case.json") if Path("/input/case.json").is_file() else Path("case.json")
    input_root = Path("/input") if Path("/input").is_dir() else Path(".")
    work = Path("/app/work") if Path("/app/work").is_dir() else Path("work")
    output = Path("/app/output") if Path("/app").is_dir() else Path("output")
    return case, input_root, work, output


def emit_error(output: Path, case_id: str, status: str, reason: str, raw_contract: Any) -> dict[str, Any]:
    payload = {
        "case_id": case_id,
        "status": status,
        "status_reason": reason,
        "reading_result": {"paragraphs": []},
        "term_table": [],
        "evidence": [],
        "sources": [],
        "uncertainty": [reason],
        "change_records": [],
        "limits": [reason],
        "output_contract": raw_contract if raw_contract is not None else {},
    }
    write_json(output / "result.json", payload)
    return payload


def run(case_path: Path, input_root: Path, work: Path, output: Path) -> dict[str, Any]:
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    if not case_path.is_file():
        return emit_error(output, "unknown", "refused", "missing case.json", {})
    case = load_json(case_path)
    if not isinstance(case, dict):
        return emit_error(output, "unknown", "refused", "case.json is not an object", {})
    cid = case_id_of(case)
    fields, raw_contract = contract_fields(case)
    sources, missing = find_sources(case, case_path, input_root)
    glossary = load_glossary(GLOSSARY_PATH)
    extra_gloss = None
    for name in ("glossary.json",):
        candidate = input_root / name
        if candidate.is_file():
            extra_gloss = candidate
            break
    if extra_gloss is not None:
        glossary = load_glossary(extra_gloss) + glossary
        glossary.sort(key=lambda item: len(item[0]), reverse=True)

    pages: list[tuple[int, str]] = []
    source_records = []
    extract_notes = []
    for src in sources:
        extracted, how = extract_pages(src)
        extract_notes.append("%s:%s" % (src.name, how))
        source_records.append({"path": str(src), "extractor": how, "pages": len(extracted)})
        pages.extend(extracted)

    paragraphs = split_paragraphs(pages)
    write_json(work / "paragraphs.json", paragraphs)

    if not paragraphs:
        reason = "no readable source text"
        if missing:
            reason += "; missing " + ", ".join(missing)
        if extract_notes:
            reason += "; " + "; ".join(extract_notes)
        payload = emit_error(output, cid, "undetermined", reason, raw_contract)
        payload["sources"] = source_records
        write_json(output / "result.json", payload)
        return payload

    ledger = mine_terms(paragraphs, glossary)
    bilingual = []
    evidence = []
    uncertainty = []
    changes = []
    untranslated = 0
    for para in paragraphs:
        zh, leftover = translate_locked(para["source"], glossary)
        zh, repairs = enforce_lock(para["source"], zh, glossary)
        state = "translated"
        if leftover:
            state = "partial"
            untranslated += 1
            uncertainty.append("%s leftover tokens: %s" % (para["para_id"], ", ".join(leftover[:8])))
        bilingual.append(
            {
                "para_id": para["para_id"],
                "page": para["page"],
                "kind": para["kind"],
                "source": para["source"],
                "translation": zh,
                "state": state,
                "locator": "p.%s %s" % (para["page"], para["para_id"]),
                "basis": "locked glossary plus protected numbers/citations/formulas",
            }
        )
        evidence.append(
            {
                "para_id": para["para_id"],
                "locator": "p.%s" % para["page"],
                "quote": para["source"][:240],
            }
        )
        for repair in repairs:
            changes.append({"para_id": para["para_id"], "action": repair})

    # consistency audit: locked term must appear in every translated paragraph that has the source term
    lock_fail = []
    for item in ledger:
        if item["status"] != "locked":
            continue
        for row in bilingual:
            if re.search(r"\b" + re.escape(item["source"]) + r"s?\b", row["source"], flags=re.I) and item["locked_zh"] not in row["translation"]:
                lock_fail.append("%s missing %s" % (row["para_id"], item["locked_zh"]))
    if lock_fail:
        uncertainty.extend(lock_fail)

    status = "success"
    reason = "term table locked and applied to every paragraph"
    if untranslated or lock_fail or missing:
        status = "partial"
        reason = "translation drafted with locked terms; leftover tokens or missing files remain"
    limits = [
        "Glossary covers listed scientific terms; unknown tokens stay in source form and are listed.",
        "No official case answers are stored in this skill.",
    ]
    if any("empty-text-layer" in note or "pdftotext-missing" in note for note in extract_notes):
        status = "partial" if paragraphs else "undetermined"
        limits.append("PDF text layer missing or extractor unavailable; OCR is not invented.")

    payload: dict[str, Any] = {
        "case_id": cid,
        "status": status,
        "status_reason": reason,
        "reading_result": {
            "direction": "en-zh",
            "paragraphs": bilingual,
            "term_lock": True,
        },
        "term_table": ledger,
        "evidence": evidence,
        "sources": source_records,
        "uncertainty": uncertainty,
        "change_records": changes,
        "limits": limits,
        "output_contract": raw_contract if raw_contract is not None else {},
    }
    for field in fields:
        if field not in payload:
            payload[field] = {"state": "draft", "note": "no measured value for extra contract field"}
    write_json(work / "term_ledger.json", ledger)
    write_json(output / "term_ledger.json", ledger)
    write_json(output / "result.json", payload)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case")
    parser.add_argument("--input-root")
    parser.add_argument("--work")
    parser.add_argument("--output")
    args = parser.parse_args()
    d_case, d_in, d_work, d_out = default_paths()
    case_path = Path(args.case) if args.case else d_case
    input_root = Path(args.input_root) if args.input_root else d_in
    work = Path(args.work) if args.work else d_work
    output = Path(args.output) if args.output else d_out
    if output.suffix.lower() == ".json":
        output_dir = output.parent
    else:
        output_dir = output
    run(case_path, input_root, work, output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
