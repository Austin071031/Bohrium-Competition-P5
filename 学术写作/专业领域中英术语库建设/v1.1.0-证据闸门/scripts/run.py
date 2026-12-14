#!/usr/bin/env python3
"""Evidence-gated bilingual term table builder.

Every candidate pair must pass five gates before it may enter terms.json:
pair_complete, quote_verified, locator_present, scope_recorded,
concept_match. Failures land in pending.json with the gate that rejected
them. The quote is re-read from disk, so a paraphrase or a quote from a
paper that was never opened cannot pass.

Stdlib only. Always writes the seven contract files plus result.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

CST = timezone(timedelta(hours=8))
CONTRACT_FILES = (
    "terms.json",
    "pending.json",
    "sources.json",
    "evidence.json",
    "changes.json",
    "run-log.json",
    "summary.md",
)
GATES = ("pair_complete", "quote_verified", "locator_present", "scope_recorded", "concept_match")

# Mechanical concept mismatches. Only directional or quantity swaps; anything
# subtler is passed through and flagged by usage_boundary for human review.
MISMATCH = (
    ("吸附", ("desorption",), ("adsorption",)),
    ("脱附", ("adsorption",), ("desorption",)),
    ("孔容", ("surface area",), ("pore volume",)),
    ("比表面积", ("pore volume", "pore volume ",), ("surface area",)),
    ("孔宽", ("particle size",), ("pore width", "pore size")),
    ("孔径", ("particle size",), ("pore width", "pore size", "pore diameter")),
)

PAIR_ZH_EN = re.compile(
    r"([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9\-·]{0,20})"
    r"\s*[（(]\s*([A-Za-z][A-Za-z0-9][A-Za-z0-9\s\-/]{0,60}?)\s*[）)]"
)
PAIR_EN_ZH = re.compile(
    r"\b([A-Z][A-Za-z][A-Za-z0-9\s\-/]{0,60}?)"
    r"\s*[（(]\s*([\u4e00-\u9fff][\u4e00-\u9fffA-Za-z0-9\-·]{0,20})\s*[）)]"
)
CONTROL_NAMES = {
    "case.json", "input.json", "task.md", "brief.json",
    "change-requests.json", "change_requests.json",
    "existing-library.json", "existing_library.json",
    "existing-evidence.json", "existing_evidence.json",
    "provenance.json", "sources.json", "manifest.json",
}
TEXT_EXT = {".md", ".txt", ".json", ".csv", ".tsv", ".yaml", ".yml", ".tex"}


def flatten_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def term_id(zh: str, en: str) -> str:
    digest = hashlib.sha1(f"{flatten_ws(zh).lower()}|{flatten_ws(en).lower()}".encode("utf-8"))
    return "TERM-" + digest.hexdigest()[:8]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def text_of(obj: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = obj.get(key)
        if isinstance(value, (str, int, float)) and str(value).strip():
            return str(value).strip()
    return ""


def find_file(root: Path, name: str) -> Path | None:
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name.lower() == name.lower():
            return path
    return None


# ---------------------------------------------------------------- inputs


def load_case(input_dir: Path) -> tuple[dict[str, Any], Path | None]:
    for name in ("case.json", "input.json"):
        path = find_file(input_dir, name)
        if path:
            try:
                data = load_json(path)
            except (OSError, json.JSONDecodeError):
                return {}, path
            return (data if isinstance(data, dict) else {"raw": data}), path
    return {}, None


def load_brief(input_dir: Path, case: dict[str, Any]) -> dict[str, Any]:
    brief = dict(case)
    path = find_file(input_dir, "brief.json")
    if path:
        try:
            loaded = load_json(path)
            if isinstance(loaded, dict):
                brief = {**loaded, **brief}
        except (OSError, json.JSONDecodeError):
            pass
    return brief


def readable(path: Path) -> tuple[str, str]:
    if path.suffix.lower() not in TEXT_EXT:
        return "", "access_failed"
    for enc in ("utf-8", "utf-8-sig"):
        try:
            return path.read_text(encoding=enc), "read"
        except UnicodeDecodeError:
            continue
        except OSError:
            return "", "access_failed"
    return "", "access_failed"


def collect_sources(input_dir: Path, case: dict[str, Any]) -> list[dict[str, Any]]:
    """One record per entry; same literature_id entries are linked, not merged."""
    catalog: list[dict[str, Any]] = []
    structured = find_file(input_dir, "sources.json")
    if structured:
        try:
            raw = load_json(structured)
        except (OSError, json.JSONDecodeError):
            raw = None
        rows: list[dict[str, Any]] = []
        if isinstance(raw, list):
            rows = [r for r in raw if isinstance(r, dict)]
        elif isinstance(raw, dict):
            for key in ("sources", "items", "rows", "entries", "records"):
                if isinstance(raw.get(key), list):
                    rows = [r for r in raw[key] if isinstance(r, dict)]
                    break
        for i, item in enumerate(rows, 1):
            catalog.append(
                {
                    "id": text_of(item, "id", "source_id") or f"S{i:02d}",
                    "literature_id": text_of(item, "literature_id", "paper_id", "doi", "文献标识"),
                    "path": text_of(item, "path", "file", "card", "source_card"),
                    "title": text_of(item, "title", "name"),
                    "read_scope": text_of(item, "read_scope", "scope", "range"),
                    "status": text_of(item, "status") or "unread",
                    "kind": text_of(item, "kind", "type") or "source_card",
                }
            )

    by_path = {str(Path(c["path"])).replace("\\", "/"): c for c in catalog if c["path"]}
    records: list[dict[str, Any]] = []
    used: set[str] = set()
    for path in sorted(input_dir.rglob("*")):
        if not path.is_file() or path.name.lower() in CONTROL_NAMES:
            continue
        rel = path.relative_to(input_dir).as_posix()
        if rel in by_path:
            entry, used = dict(by_path[rel]), used | {by_path[rel]["id"]}
        else:
            entry = {
                "id": "", "literature_id": "", "path": rel,
                "title": path.stem, "read_scope": "", "status": "", "kind": "file",
            }
        text, status = readable(path)
        if not entry["id"]:
            entry["id"] = f"S{len(records)+1:02d}"
        entry["path"] = rel
        # A declared missing/access_failed/unread status outranks a readable file:
        # the organizer said the full text was not obtained, so it licenses nothing.
        declared = entry["status"]
        if declared in {"access_failed", "missing", "unread"}:
            entry["status"] = declared
        else:
            entry["status"] = status
        entry["literature_id"] = entry["literature_id"] or entry["id"]
        entry["read_scope"] = entry["read_scope"] or (
            f"full local file, {len(text.splitlines())} lines" if status == "read" else "not read"
        )
        entry["_text"] = text
        records.append(entry)

    for entry in catalog:
        if entry["id"] in used:
            continue
        records.append({**entry, "literature_id": entry["literature_id"] or entry["id"],
                        "status": "missing", "_text": ""})

    groups: dict[str, list[str]] = {}
    for rec in records:
        groups.setdefault(rec["literature_id"], []).append(rec["id"])
    for rec in records:
        rec["same_paper_entries"] = [x for x in groups[rec["literature_id"]] if x != rec["id"]]
    return records


# ---------------------------------------------------------------- candidates


def candidates_from_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract (zh, en, quote, locator, source) tuples; no gating here."""
    out: list[dict[str, Any]] = []
    for rec in records:
        text = rec.get("_text") or ""
        if not text:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped or stripped.startswith(("#", "//", "|")):
                continue
            for match in PAIR_ZH_EN.finditer(line):
                out.append({
                    "zh": match.group(1).strip(),
                    "en": match.group(2).strip(),
                    "quote": stripped,
                    "locator": f"{rec['path']}:{line_no}",
                    "source_id": rec["id"],
                })
            for match in PAIR_EN_ZH.finditer(line):
                out.append({
                    "zh": match.group(2).strip(),
                    "en": match.group(1).strip(),
                    "quote": stripped,
                    "locator": f"{rec['path']}:{line_no}",
                    "source_id": rec["id"],
                })
    return out


def candidates_from_case(case: dict[str, Any]) -> list[dict[str, Any]]:
    """Case files may already carry candidate rows with quotes and locators."""
    out: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for key in ("candidates", "terms", "existing_library", "library", "items"):
        value = case.get(key)
        if isinstance(value, list):
            rows = [r for r in value if isinstance(r, dict)]
            break
    for row in rows:
        zh = text_of(row, "zh", "zh_term", "chinese", "term_zh", "中文")
        en = text_of(row, "en", "en_term", "english", "term_en", "英文")
        out.append({
            "zh": zh,
            "en": en,
            "quote": text_of(row, "quote", "excerpt", "short_quote", "原文短引文"),
            "locator": text_of(row, "locator", "location", "position", "具体位置"),
            "source_id": text_of(row, "source_id", "source", "文献标识"),
            "target_id": text_of(row, "id", "term_id"),
        })
    return out


# ---------------------------------------------------------------- gates


def quote_in_text(quote: str, text: str) -> bool:
    if not quote:
        return False
    needle = flatten_ws(quote)
    hay = flatten_ws(text)
    return bool(needle) and needle in hay


def line_at(text: str, line_no: int) -> str:
    lines = text.splitlines()
    if 1 <= line_no <= len(lines):
        return flatten_ws(lines[line_no - 1])
    return ""


def concept_mismatch(zh: str, en: str) -> str:
    zl, el = zh.lower(), en.lower()
    for zh_key, bad, must_include in MISMATCH:
        if zh_key in zh and any(token in el for token in bad):
            return f"{zh_key} paired with {el!r}"
    return ""


def apply_gates(
    candidates: list[dict[str, Any]],
    records: list[dict[str, Any]],
    declared_subfield: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    by_source = {rec["id"]: rec for rec in records}
    by_path = {rec["path"]: rec for rec in records}
    passed: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    counts = {gate: 0 for gate in GATES}
    seen: dict[str, dict[str, Any]] = {}

    for cand in candidates:
        zh, en = cand["zh"], cand["en"]
        tid = cand.get("target_id") or term_id(zh, en)
        rec = by_source.get(cand["source_id"]) or by_path.get(cand["locator"].rsplit(":", 1)[0])
        gate, reason = "", ""

        if not zh.strip() or not en.strip():
            counts["pair_complete"] += 1
            gate, reason = "pair_complete", "Chinese or English form is empty"
        elif not cand["quote"]:
            counts["quote_verified"] += 1
            gate, reason = "quote_verified", "no short original quote was recorded"
        elif rec is None:
            counts["quote_verified"] += 1
            gate, reason = "quote_verified", "the named source is not present in this case"
        elif not quote_in_text(cand["quote"], rec.get("_text") or ""):
            counts["quote_verified"] += 1
            gate, reason = "quote_verified", f"quote not found verbatim in {rec['path']}"
        else:
            parts = cand["locator"].rsplit(":", 1)
            ok_locator = len(parts) == 2 and parts[1].isdigit()
            if not ok_locator:
                counts["locator_present"] += 1
                gate, reason = "locator_present", f"locator {cand['locator']!r} is not file:line"
            elif not quote_in_text(cand["quote"], line_at(rec.get("_text") or "", int(parts[1]))):
                counts["locator_present"] += 1
                gate, reason = "locator_present", f"line {parts[1]} of {rec['path']} does not contain the quote"
            elif rec.get("status") != "read" or not rec.get("read_scope"):
                counts["scope_recorded"] += 1
                gate, reason = "scope_recorded", f"source {rec['id']} status is {rec.get('status')!r}"
            else:
                bad = concept_mismatch(zh, en)
                if bad:
                    counts["concept_match"] += 1
                    gate, reason = "concept_match", f"concept mismatch: {bad}"

        if gate:
            pending.append({
                "id": tid, "zh": zh, "en": en, "gate": gate, "reason": reason,
                "source_id": rec["id"] if rec else cand["source_id"], "evidence_ids": [],
            })
            continue

        ev_id = f"EV-{rec['id']}-{cand['locator'].rsplit(':', 1)[1]}"
        if tid in seen:
            term = seen[tid]
            if ev_id not in term["evidence_ids"]:
                term["evidence_ids"].append(ev_id)
                evidence.append({
                    "id": ev_id, "source_id": rec["id"], "literature_id": rec["literature_id"],
                    "quote": cand["quote"], "locator": cand["locator"],
                    "read_scope": rec["read_scope"], "term_ids": [tid], "verified": True,
                })
            continue
        evidence.append({
            "id": ev_id, "source_id": rec["id"], "literature_id": rec["literature_id"],
            "quote": cand["quote"], "locator": cand["locator"],
            "read_scope": rec["read_scope"], "term_ids": [tid], "verified": True,
        })
        term = {
            "id": tid, "zh": zh, "en": en, "subfield": declared_subfield,
            "definition": "", "usage_boundary": "Only as used in the quoted local excerpt.",
            "aliases": [], "evidence_ids": [ev_id], "inclusion_status": "collected",
            "review_status": "draft", "origin": rec["kind"],
        }
        seen[tid] = term
        passed.append(term)

    return passed, pending, evidence, counts


def merge_variants(terms: list[dict[str, Any]], changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge only identical forms and the 孔容/孔容积 style single-character variant."""
    kept: list[dict[str, Any]] = []
    index: dict[tuple[str, str], dict[str, Any]] = {}
    for term in terms:
        key = (flatten_ws(term["zh"]).lower(), flatten_ws(term["en"]).lower())
        dest = index.get(key)
        reason = "identical_forms"
        if dest is None:
            for existing in kept:
                ek = (flatten_ws(existing["zh"]).lower(), flatten_ws(existing["en"]).lower())
                if ek[1] == key[1] and ek[0].replace("积", "") == key[0].replace("积", ""):
                    dest, reason = existing, "variant_form"
                    break
        if dest is None:
            kept.append(term)
            index[key] = term
            continue
        for alias in [term["zh"], *term.get("aliases", [])]:
            if alias and alias not in dest["aliases"] and alias not in {dest["zh"], dest["en"]}:
                dest["aliases"].append(alias)
        for ev_id in term["evidence_ids"]:
            if ev_id not in dest["evidence_ids"]:
                dest["evidence_ids"].append(ev_id)
        changes.append({
            "id": f"CH-{len(changes)+1:03d}", "action": "merge", "term_id": dest["id"],
            "merged_from": term["id"],
            "before": {"zh": term["zh"], "en": term["en"], "id": term["id"]},
            "after": {"zh": dest["zh"], "en": dest["en"], "aliases": list(dest["aliases"])},
            "justification": reason, "locator": "scripts/run.py:merge_variants",
        })
    return kept


def fill_definitions(terms: list[dict[str, Any]], evidence: list[dict[str, Any]]) -> None:
    """A concrete definition from the attested quote beats a generic sentence."""
    by_id = {row["id"]: row for row in evidence}
    for term in terms:
        rows = [by_id[e] for e in term["evidence_ids"] if e in by_id]
        if not rows:
            continue
        quote = rows[0]["quote"]
        term["definition"] = f"Illustrated by the local excerpt: {quote[:160]}"
        term["usage_boundary"] = (
            f"Confirmed only in {rows[0]['locator']}; no broader usage claim is made."
        )


def requested_pending(
    brief: dict[str, Any], terms: list[dict[str, Any]], pending: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Themes with no verified pair. A theme already awaiting evidence is not repeated."""
    out: list[dict[str, Any]] = []
    covered = " ".join(f"{t['zh']} {t['en']}".lower() for t in terms)
    held = " ".join(f"{p.get('zh','')} {p.get('en','')}".lower() for p in pending)
    for i, theme in enumerate(as_list(brief.get("concept_themes") or brief.get("themes")), 1):
        theme = str(theme).strip()
        if not theme:
            continue
        low = theme.lower()
        if low in covered or low in held:
            continue
        out.append({
            "id": f"P{i:02d}", "zh": theme, "en": "", "gate": "requested_addition",
            "reason": "Theme was requested, but no local pair with a verified quote and locator exists. Not invented.",
            "source_id": "", "evidence_ids": [],
        })
    return out


# ---------------------------------------------------------------- outputs


def write_summary(
    path: Path, case_id: str, task_type: str, domain: str,
    terms: list[dict[str, Any]], pending: list[dict[str, Any]],
    target: int | None, incomplete: list[str],
) -> None:
    lines = [
        f"# Terminology run summary — {case_id}",
        "",
        "## Scope",
        f"- Task type: `{task_type}`",
        f"- Declared domain: {domain or 'not stated'}",
        f"- Quantity target: {target if target is not None else 'not stated'} (recorded, never padded)",
        f"- Network: offline; no retrieval step was performed or claimed",
        "",
        "## Collected",
    ]
    if terms:
        for term in terms:
            lines.append(
                f"- `{term['id']}` {term['zh']} / {term['en']} — evidence {', '.join(term['evidence_ids'])}"
            )
    else:
        lines.append("- None cleared all five gates.")
    lines += ["", "## Pending"]
    if pending:
        for item in pending:
            lines.append(f"- `{item['id']}` {item.get('zh','')} / {item.get('en','')} — "
                         f"gate `{item.get('gate')}`: {item.get('reason')}")
    else:
        lines.append("- Empty.")
    lines += ["", "## Incomplete and limits"]
    lines += [f"- {item}" for item in incomplete] or ["- None recorded."]
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evidence-gated bilingual term table builder")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_dir, work_dir, output_dir = Path(args.input), Path(args.work), Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()

    case, case_path = load_case(input_dir)
    brief = load_brief(input_dir, case)
    case_id = text_of(case, "case_id", "id", "caseId") or (case_path.stem if case_path else "unknown")
    domain = text_of(brief, "domain", "field") or text_of(case, "domain", "field")
    subfield = text_of(brief, "subfield", "sub_direction") or domain
    target = brief.get("quantity_target") or brief.get("target_count")
    target = target if isinstance(target, int) else None
    task_type = text_of(case, "task_type", "mode", "case_type") or "build"

    records = collect_sources(input_dir, case)
    candidates = candidates_from_records(records) + candidates_from_case(case)
    terms, pending, evidence, gate_counts = apply_gates(candidates, records, subfield)
    changes: list[dict[str, Any]] = []
    terms = merge_variants(terms, changes)
    fill_definitions(terms, evidence)
    pending += requested_pending(brief, terms, pending)

    incomplete: list[str] = []
    uncertainties: list[str] = []
    if not case_path:
        incomplete.append("Neither case.json nor input.json was found under the input directory.")
    if not candidates:
        incomplete.append("No candidate pair was found; the materials may use a different notation.")
    unread = [r for r in records if r["status"] != "read"]
    if unread:
        uncertainties.append("Sources not read: " + ", ".join(f"{r['id']}={r['status']}" for r in unread))
    gap = max(0, target - len(terms)) if target else 0
    if gap:
        incomplete.append(
            f"Collected {len(terms)} verified terms against a target of {target}; "
            "the gap is materials, not invention."
        )
    incomplete.append("Structure and gate checks are not academic review; review_status stays draft.")

    contract = case.get("output_contract") if isinstance(case.get("output_contract"), dict) else {}
    contract = dict(contract)
    for key, name in (("terms_file", "terms.json"), ("pending_file", "pending.json"),
                      ("sources_file", "sources.json"), ("evidence_file", "evidence.json"),
                      ("changes_file", "changes.json"), ("run_log_file", "run-log.json"),
                      ("summary_file", "summary.md")):
        contract.setdefault(key, name)
    contract["case_id"] = case_id
    contract["files_written"] = list(CONTRACT_FILES) + ["result.json"]

    public_sources = [
        {k: v for k, v in rec.items() if not k.startswith("_")} for rec in records
    ]
    write_json(output_dir / "terms.json",
               {"schema": "terms/v1", "case_id": case_id, "count": len(terms), "terms": terms})
    write_json(output_dir / "pending.json",
               {"schema": "pending/v1", "count": len(pending), "pending": pending})
    write_json(output_dir / "sources.json",
               {"schema": "sources/v1", "count": len(public_sources), "sources": public_sources})
    write_json(output_dir / "evidence.json",
               {"schema": "evidence/v1", "count": len(evidence), "evidence": evidence})
    write_json(output_dir / "changes.json",
               {"schema": "changes/v1", "count": len(changes), "changes": changes})

    log = {
        "schema": "run-log/v1", "case_id": case_id, "task_type": task_type,
        "started_at": datetime.now(CST).isoformat(timespec="seconds"),
        "duration_ms": int((time.time() - started) * 1000),
        "input": {"path": input_dir.as_posix(),
                  "files": sorted(p.name for p in input_dir.rglob("*") if p.is_file())},
        "conditions": {"network": "offline", "python": sys.version.split()[0]},
        "gates": gate_counts,
        "candidates": len(candidates),
        "commands": ["python3 scripts/run.py"],
        "incomplete": incomplete,
    }
    write_json(output_dir / "run-log.json", log)
    write_summary(output_dir / "summary.md", case_id, task_type, domain,
                  terms, pending, target, incomplete)

    complete = (
        not incomplete
        and not unread
        and all(row.get("verified") for row in evidence)
        and all((output_dir / name).is_file() for name in CONTRACT_FILES)
    )
    write_json(output_dir / "result.json", {
        "case_id": case_id,
        "status": "complete" if complete else "partial",
        "outcome": "partial",
        "task_type": task_type, "domain": domain,
        "quantity_target": target, "terms_count": len(terms),
        "pending_count": len(pending), "quantity_gap": gap,
        "output_contract": contract,
        "artifacts": {name: str(output_dir / name) for name in list(CONTRACT_FILES) + ["result.json"]},
        "uncertainties": uncertainties + incomplete,
        "notes": ["Example fixtures are synthetic unless the input names an official case."],
    })
    return 0


if __name__ == "__main__":
    sys.exit(main())
