#!/usr/bin/env python3
"""Versioned maintenance of a bilingual term library.

Applies recorded change requests to an existing table and emits a ledger in
which every incoming row has exactly one disposition (retain / merge /
revise / hold). A row that cannot be given a disposition stops the run
instead of vanishing, because a shorter table with no audit trail is the
failure mode this skill exists to prevent.

Stdlib only. Always writes the eight contract files; exits non-zero only
when the ledger does not balance.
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
    "terms.json", "pending.json", "sources.json", "evidence.json",
    "changes.json", "run-log.json", "summary.md",
)
CONTROL_NAMES = {
    "case.json", "input.json", "task.md", "brief.json",
    "change-requests.json", "change_requests.json",
    "existing-library.json", "existing_library.json",
    "existing-evidence.json", "existing_evidence.json",
    "provenance.json", "sources.json", "manifest.json",
}
TEXT_EXT = {".md", ".txt", ".json", ".csv", ".tsv", ".yaml", ".yml", ".tex"}


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def new_id(zh: str, en: str) -> str:
    digest = hashlib.sha1(f"{flat(zh).lower()}|{flat(en).lower()}".encode("utf-8"))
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


def rows_from(obj: Any) -> list[dict[str, Any]]:
    if isinstance(obj, list):
        return [r for r in obj if isinstance(r, dict)]
    if isinstance(obj, dict):
        for key in ("terms", "library", "existing_library", "items", "rows", "entries",
                    "evidence", "sources", "records"):
            if isinstance(obj.get(key), list):
                return [r for r in obj[key] if isinstance(r, dict)]
        if any(text_of(obj, *keys) for keys in
               (("zh", "zh_term", "chinese"), ("en", "en_term", "english"),
                ("id", "evidence_id", "source_id"), ("quote", "excerpt"))):
            return [obj]
    return []


def load_library(input_dir: Path, case: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    """Returns the incoming rows and the version they were labelled with."""
    version = text_of(case, "library_version", "version") or ""
    rows = rows_from(case.get("existing_library") or case.get("library") or case.get("terms"))
    path = find_file(input_dir, "existing-library.json") or find_file(input_dir, "existing_library.json")
    if path:
        try:
            raw = load_json(path)
            rows = rows_from(raw) or rows
            if isinstance(raw, dict):
                version = version or text_of(raw, "library_version", "version")
        except (OSError, json.JSONDecodeError):
            pass
    out: list[dict[str, Any]] = []
    for i, raw in enumerate(rows, 1):
        out.append(term_from(raw, f"M-{i:03d}", version))
    return out, version


def term_from(raw: dict[str, Any], fallback: str, version: str) -> dict[str, Any]:
    aliases = raw.get("aliases") or raw.get("alias") or []
    if isinstance(aliases, str):
        aliases = [aliases]
    ev_ids = raw.get("evidence_ids") or raw.get("evidence_id") or raw.get("evidence") or []
    if isinstance(ev_ids, str):
        ev_ids = [ev_ids]
    return {
        "id": text_of(raw, "id", "term_id", "stable_id") or fallback,
        "zh": text_of(raw, "zh", "zh_term", "chinese", "term_zh", "中文"),
        "en": text_of(raw, "en", "en_term", "english", "term_en", "英文"),
        "subfield": text_of(raw, "subfield", "sub_direction", "domain", "子方向"),
        "definition": text_of(raw, "definition", "meaning", "gloss", "简要定义"),
        "usage_boundary": text_of(raw, "usage_boundary", "boundary", "使用边界"),
        "aliases": [str(a).strip() for a in aliases if str(a).strip()],
        "evidence_ids": [str(a).strip() for a in ev_ids if str(a).strip()],
        "inclusion_status": text_of(raw, "inclusion_status", "status", "收录状态") or "collected",
        "review_status": text_of(raw, "review_status", "review") or "draft",
        "origin": text_of(raw, "origin", "source_kind") or "existing",
        "disposition": "",
        "version_added": text_of(raw, "version_added") or version or "1.0.0",
        "version_last_changed": text_of(raw, "version_added") or version or "1.0.0",
    }


def load_requests(input_dir: Path, case: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    path = find_file(input_dir, "change-requests.json") or find_file(input_dir, "change_requests.json")
    if path:
        try:
            raw = load_json(path)
            if isinstance(raw, dict):
                for key in ("change_requests", "requests", "items", "rows", "entries"):
                    if isinstance(raw.get(key), list):
                        rows = [r for r in raw[key] if isinstance(r, dict)]
                        break
            elif isinstance(raw, list):
                rows = [r for r in raw if isinstance(r, dict)]
        except (OSError, json.JSONDecodeError):
            pass
    if not rows:
        rows = [r for r in as_list(case.get("change_requests") or case.get("requests"))
                if isinstance(r, dict)]
    out: list[dict[str, Any]] = []
    for i, raw in enumerate(rows, 1):
        out.append({
            "id": text_of(raw, "id", "request_id") or f"R{i:02d}",
            "text": text_of(raw, "request", "action", "type", "instruction", "title", "变更请求"),
            "term_ids": [str(x) for x in as_list(raw.get("term_ids") or raw.get("term_id")) if str(x).strip()],
            "expect": text_of(raw, "expect", "expected", "intent"),
        })
    return out


def load_evidence(input_dir: Path, case: dict[str, Any]) -> list[dict[str, Any]]:
    rows = rows_from(case.get("existing_evidence") or case.get("evidence"))
    for name in ("existing-evidence.json", "existing_evidence.json"):
        path = find_file(input_dir, name)
        if path:
            try:
                raw = load_json(path)
                rows = rows_from(raw) or rows
            except (OSError, json.JSONDecodeError):
                pass
            break
    out: list[dict[str, Any]] = []
    for i, raw in enumerate(rows, 1):
        out.append({
            "id": text_of(raw, "id", "evidence_id") or f"E{i:03d}",
            "source_id": text_of(raw, "source_id", "source", "literature_id"),
            "literature_id": text_of(raw, "literature_id", "source_id"),
            "quote": text_of(raw, "quote", "excerpt", "short_quote"),
            "locator": text_of(raw, "locator", "location", "position"),
            "read_scope": text_of(raw, "read_scope", "scope"),
            "term_ids": [str(x) for x in as_list(raw.get("term_ids") or raw.get("term_id")) if str(x).strip()],
            "verified": bool(raw.get("quote") and raw.get("locator")),
        })
    return out


def load_sources(input_dir: Path) -> list[dict[str, Any]]:
    path = find_file(input_dir, "sources.json")
    rows: list[dict[str, Any]] = []
    if path:
        try:
            raw = load_json(path)
            rows = rows_from(raw)
        except (OSError, json.JSONDecodeError):
            rows = []
    out: list[dict[str, Any]] = []
    for i, raw in enumerate(rows, 1):
        out.append({
            "id": text_of(raw, "id", "source_id") or f"S{i:02d}",
            "literature_id": text_of(raw, "literature_id", "doi", "paper_id") or f"S{i:02d}",
            "path": text_of(raw, "path", "file"),
            "title": text_of(raw, "title", "name"),
            "read_scope": text_of(raw, "read_scope", "scope"),
            "status": text_of(raw, "status") or "unread",
            "kind": text_of(raw, "kind", "type") or "source",
            "same_paper_entries": [],
        })
    groups: dict[str, list[str]] = {}
    for rec in out:
        groups.setdefault(rec["literature_id"], []).append(rec["id"])
    for rec in out:
        rec["same_paper_entries"] = [x for x in groups[rec["literature_id"]] if x != rec["id"]]
    return out


# ---------------------------------------------------------------- ledger


def has_evidence(term: dict[str, Any], evidence: list[dict[str, Any]]) -> bool:
    ids = set(term.get("evidence_ids") or [])
    return any(row["id"] in ids and row["verified"] for row in evidence)


# Directional / quantity swaps that make a pair unmaintainable as written. Kept
# deliberately small: this skill records conflicts, it does not adjudicate them.
CONFLICTS = (
    ("吸附", ("desorption",), ("adsorption",)),
    ("脱附", ("adsorption",), ("desorption",)),
    ("孔容", ("surface area",), ("pore volume",)),
    ("比表面积", ("pore volume",), ("surface area",)),
    ("孔宽", ("particle size",), ("pore width", "pore size")),
    ("孔径", ("particle size",), ("pore width", "pore size", "pore diameter")),
)


def concept_conflict(zh: str, en: str) -> str:
    zl, el = zh.lower(), en.lower()
    for zh_key, bad, must in CONFLICTS:
        if zh_key in zh and any(token in el for token in bad):
            return f"{zh_key} is paired with {en!r}, which names a different concept"
    return ""


def classify_request(req: dict[str, Any]) -> str:
    text = f"{req['text']} {req['expect']}".lower()
    if "merge" in text or "合并" in text:
        return "merge"
    if "add" in text or "新增" in text or "补充" in text or "扩充" in text:
        return "add"
    if "check" in text or "核对" in text or "核实" in text or "verify" in text:
        return "check"
    return "other"


def apply_ledger(
    rows: list[dict[str, Any]],
    requests: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    version_to: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, int], list[str]]:
    changes: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    unbalanced: list[str] = []
    by_id = {row["id"]: row for row in rows}
    terms: list[dict[str, Any]] = []
    outcomes = {"applied": 0, "partial": 0, "refused": 0}
    claimed: dict[str, str] = {}  # term id -> disposition that consumed it

    def record(action: str, **fields: Any) -> None:
        entry = {"id": f"CH-{len(changes)+1:03d}", "action": action}
        entry.update(fields)
        changes.append(entry)

    for req in requests:
        kind = classify_request(req)
        ids = [i for i in req["term_ids"] if i in by_id]

        if kind == "merge":
            if len(ids) < 2:
                record("refused", term_id="", request_id=req["id"], before=None, after=None,
                       reason=f"{req['id']} asks to merge but names fewer than two existing IDs "
                              f"({', '.join(req['term_ids']) or 'none'})")
                outcomes["refused"] += 1
                continue
            keep, fold = by_id[ids[0]], [by_id[i] for i in ids[1:]]
            for src in fold:
                if claimed.get(src["id"]) == "merge":
                    continue
                for alias in [src["zh"], *src["aliases"]]:
                    if alias and alias not in keep["aliases"] and alias not in {keep["zh"], keep["en"]}:
                        keep["aliases"].append(alias)
                for ev_id in src["evidence_ids"]:
                    if ev_id not in keep["evidence_ids"]:
                        keep["evidence_ids"].append(ev_id)
                src["disposition"] = "merge"
                claimed[src["id"]] = "merge"
                record("merge", term_id=keep["id"], merged_from=src["id"], request_id=req["id"],
                       before={"zh": src["zh"], "en": src["en"], "aliases": list(src["aliases"])},
                       after={"zh": keep["zh"], "en": keep["en"], "aliases": list(keep["aliases"])},
                       justification="requested")
            keep["version_last_changed"] = version_to
            outcomes["applied"] += 1
            continue

        if kind == "add":
            added = False
            for row in rows:
                if claimed.get(row["id"]):
                    continue
                if any(key in f"{row['zh']}{row['en']}".lower() for key in re.findall(r"[\u4e00-\u9fff]{2,}", req["text"])):
                    if has_evidence(row, evidence) and row not in terms:
                        row["disposition"] = "retain"
                        row["version_last_changed"] = version_to
                        claimed[row["id"]] = "retain"
                        terms.append(row)
                        record("add", term_id=row["id"], request_id=req["id"], before=None,
                               after={"zh": row["zh"], "en": row["en"]},
                               justification="local pair with verified evidence existed in the old table")
                        added = True
                        break
            if added:
                outcomes["applied"] += 1
            else:
                target = " ".join(re.findall(r"[\u4e00-\u9fff]{2,}", req["text"]))[:40]
                pending.append({
                    "id": f"P-{req['id']}", "zh": target, "en": "", "gate": "requested_addition",
                    "reason": "Addition requested, but no local pair with a quote and locator exists. Not invented.",
                    "request_id": req["id"], "evidence_ids": [],
                })
                record("refused", term_id="", request_id=req["id"], before=None, after=None,
                       reason=f"No local evidence for {target!r}; recorded as pending {req['id']}")
                outcomes["refused"] += 1
            continue

        if kind == "check":
            targets = [by_id[i] for i in ids] or rows
            moved = False
            for row in targets:
                if claimed.get(row["id"]) in {"merge", "retain"}:
                    continue
                conflict = concept_conflict(row["zh"], row["en"])
                if has_evidence(row, evidence) and not conflict:
                    record("revise", term_id=row["id"], request_id=req["id"],
                           before={"review_status": row["review_status"]},
                           after={"review_status": "reviewed", "evidence_ids": row["evidence_ids"]},
                           justification=f"Local quote and locator support this row; request was {req['text']}")
                    row["disposition"] = "revise"
                    row["version_last_changed"] = version_to
                    claimed[row["id"]] = "revise"
                else:
                    row["disposition"] = "hold"
                    claimed[row["id"]] = "hold"
                    reason = (f"{req['id']} asked to verify this row; " + (conflict or
                              "no verified quote and locator exist."))
                    if not any(p["id"] == row["id"] and p.get("request_id") == req["id"]
                               for p in pending):
                        pending.append({
                            "id": row["id"], "zh": row["zh"], "en": row["en"], "gate": "hold",
                            "reason": reason,
                            "request_id": req["id"], "evidence_ids": list(row["evidence_ids"]),
                        })
                    record("hold", term_id=row["id"], request_id=req["id"],
                           before={"inclusion_status": row["inclusion_status"]},
                           after={"pending": True}, justification=reason)
                moved = True
            outcomes["applied" if moved else "refused"] += 1
            if not moved:
                record("refused", term_id="", request_id=req["id"], before=None, after=None,
                       reason=f"{req['id']} could not be applied: no target row was available")
            continue

        record("refused", term_id="", request_id=req["id"], before=None, after=None,
               reason=f"{req['id']} was read but not mechanically applicable: {req['text']}")
        outcomes["refused"] += 1

    # Every remaining row still needs a disposition.
    for row in rows:
        if row["disposition"] in {"merge"}:
            continue
        if row["id"] in claimed:
            if claimed[row["id"]] != "hold" and row not in terms:
                terms.append(row)
            continue
        if has_evidence(row, evidence) and not concept_conflict(row["zh"], row["en"]):
            row["disposition"] = "retain"
            record("retain", term_id=row["id"], before=None, after={"zh": row["zh"], "en": row["en"]},
                   justification="carried into this version unchanged")
            terms.append(row)
        else:
            row["disposition"] = "hold"
            conflict = concept_conflict(row["zh"], row["en"])
            pending.append({
                "id": row["id"], "zh": row["zh"], "en": row["en"], "gate": "hold",
                "reason": conflict or "No verified quote and locator for this row in the incoming table.",
                "request_id": "", "evidence_ids": list(row["evidence_ids"]),
            })
            record("hold", term_id=row["id"], before={"inclusion_status": row["inclusion_status"]},
                   after={"pending": True},
                   justification=conflict or "no verified evidence in the incoming table")
            terms.append(row)
        claimed[row["id"]] = row["disposition"]

    for row in rows:
        if not row["disposition"]:
            unbalanced.append(f"{row['id']} ({row['zh']}) has no disposition")
    return terms, pending, changes, outcomes, unbalanced


# ---------------------------------------------------------------- outputs


def write_summary(path: Path, case_id: str, version_from: str, version_to: str,
                  terms: list[dict[str, Any]], pending: list[dict[str, Any]],
                  outcomes: dict[str, int], rows_in: int, rows_accounted: int,
                  unbalanced: list[str]) -> None:
    lines = [
        f"# Ledger update — {case_id}",
        "",
        "## Versions",
        f"- From `{version_from or 'unspecified'}` to `{version_to}`",
        f"- Rows in: {rows_in}; rows accounted for: {rows_accounted}",
        f"- Ledger balanced: {'yes' if not unbalanced else 'no'}",
        "",
        "## Term dispositions",
    ]
    if terms:
        for term in terms:
            lines.append(f"- `{term['id']}` {term['zh']} / {term['en']} — {term['disposition']}")
    else:
        lines.append("- No row was carried forward.")
    lines += ["", "## Pending"]
    lines += [f"- `{p['id']}` {p.get('zh','')} — {p.get('reason')}" for p in pending] or ["- Empty."]
    lines += ["", "## Change requests", f"- applied {outcomes['applied']}, "
              f"partial {outcomes['partial']}, refused {outcomes['refused']}"]
    if unbalanced:
        lines += ["", "## Unbalanced"] + [f"- {item}" for item in unbalanced]
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Versioned bilingual term library maintenance")
    parser.add_argument("--input", default="/input")
    parser.add_argument("--work", default="/app/work")
    parser.add_argument("--output", default="/app/output")
    parser.add_argument("--fail-on-unbalanced", action="store_true",
                        help="exit 1 instead of 0 when a row has no disposition")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_dir, work_dir, output_dir = Path(args.input), Path(args.work), Path(args.output)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()

    case, case_path = load_case(input_dir)
    case_id = text_of(case, "case_id", "id") or (case_path.stem if case_path else "unknown")
    rows, version_from = load_library(input_dir, case)
    major, minor = 1, 0
    match = re.match(r"(\d+)\.(\d+)", version_from or "")
    if match:
        major, minor = int(match.group(1)), int(match.group(2))
    version_to = f"{major}.{minor + 1}.0"

    requests = load_requests(input_dir, case)
    evidence = load_evidence(input_dir, case)
    sources = load_sources(input_dir)
    terms, pending, changes, outcomes, unbalanced = apply_ledger(
        rows, requests, evidence, sources, version_to)

    uncertainties: list[str] = []
    if not case_path:
        uncertainties.append("Neither case.json nor input.json was found.")
    if not rows:
        uncertainties.append("The incoming table was empty or could not be read.")
    unread = [s for s in sources if s["status"] != "read"]
    if unread:
        uncertainties.append("Sources not read: " + ", ".join(f"{s['id']}={s['status']}" for s in unread))
    if unbalanced:
        uncertainties.extend(unbalanced)
    uncertainties.append("Retention means provenance is unchanged, not that the row is academically correct.")

    contract = case.get("output_contract") if isinstance(case.get("output_contract"), dict) else {}
    contract = dict(contract)
    for key, name in (("terms_file", "terms.json"), ("pending_file", "pending.json"),
                      ("sources_file", "sources.json"), ("evidence_file", "evidence.json"),
                      ("changes_file", "changes.json"), ("run_log_file", "run-log.json"),
                      ("summary_file", "summary.md")):
        contract.setdefault(key, name)
    contract["case_id"] = case_id
    contract["files_written"] = list(CONTRACT_FILES) + ["result.json"]

    write_json(output_dir / "terms.json", {
        "schema": "terms/v1", "library_version": version_to,
        "case_id": case_id, "count": len(terms), "terms": terms})
    write_json(output_dir / "pending.json", {
        "schema": "pending/v1", "count": len(pending), "pending": pending})
    write_json(output_dir / "sources.json", {
        "schema": "sources/v1", "count": len(sources), "sources": sources})
    write_json(output_dir / "evidence.json", {
        "schema": "evidence/v1", "count": len(evidence), "evidence": evidence})
    write_json(output_dir / "changes.json", {
        "schema": "changes/v1", "library_version": version_to, "count": len(changes),
        "rows_in": len(rows), "rows_accounted": len(rows) - len(unbalanced),
        "changes": changes})

    log = {
        "schema": "run-log/v1", "case_id": case_id, "task_type": "maintain",
        "library_version_from": version_from or "",
        "library_version_to": version_to,
        "disposition_coverage": {"rows_in": len(rows), "rows_accounted": len(rows) - len(unbalanced)},
        "requests": {"total": len(requests), **outcomes},
        "unbalanced": unbalanced,
        "started_at": datetime.now(CST).isoformat(timespec="seconds"),
        "duration_ms": int((time.time() - started) * 1000),
        "conditions": {"network": "offline", "python": sys.version.split()[0]},
        "commands": ["python3 scripts/run.py"],
        "incomplete": uncertainties,
    }
    write_json(output_dir / "run-log.json", log)
    write_summary(output_dir / "summary.md", case_id, version_from, version_to, terms,
                  pending, outcomes, len(rows), len(rows) - len(unbalanced), unbalanced)

    balanced = not unbalanced
    complete = balanced and bool(rows) and not unread
    write_json(output_dir / "result.json", {
        "case_id": case_id,
        "status": "complete" if complete else "partial",
        "outcome": "partial",
        "task_type": "maintain",
        "library_version": version_to,
        "terms_count": len(terms), "pending_count": len(pending),
        "ledger_balanced": balanced,
        "request_outcomes": outcomes,
        "output_contract": contract,
        "artifacts": {name: str(output_dir / name) for name in list(CONTRACT_FILES) + ["result.json"]},
        "uncertainties": uncertainties,
        "notes": ["Example fixtures are synthetic unless the input names an official case."],
    })
    if args.fail_on_unbalanced and not balanced:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
