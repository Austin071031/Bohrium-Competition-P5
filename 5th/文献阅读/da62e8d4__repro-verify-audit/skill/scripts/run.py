#!/usr/bin/env python3
"""Integrated verification: source ledger, actual runs, then a fail-closed gate.

A within_tolerance conclusion is kept only when the claim has a locator,
the measured number came from an actual run, and the delta is recomputed.
Failed gates stay in the audit. Missing original materials stay registered.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

NUM = r"[-+]?(?:\d+\.\d+|\d+|\.\d+)(?:[eE][-+]?\d+)?"
CLAIM_RE = re.compile(rf"(?P<label>.*?)(?P<value>{NUM})\s*,\s*tolerance\s*(?P<tol>{NUM})\s*$", re.I)
CLAIM_RE2 = re.compile(rf"(?P<label>.*?)(?P<value>{NUM})\s*(?:±|\+/-)\s*(?P<tol>{NUM})", re.I)
MISS_RE = re.compile(r"(not bundled|not provided|is missing|are missing|requires application|not reported|unavailable)", re.I)
PARAM_RE = re.compile(rf"\b(?P<name>alpha|seed|random seed|learning rate|lr)\s*[:=]\s*(?P<value>{NUM})", re.I)
SKIP_PY = {"setup.py", "conftest.py"}


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def loc(path: Path, line: int | None, root: Path) -> str:
    try:
        rel = Path(os.path.relpath(path.resolve(), root.resolve()))
    except Exception:
        rel = path
    return f"{rel}:{line}" if line else str(rel)


def list_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return [p for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"]


def contract_fields(case: dict[str, Any]) -> list[str]:
    names = ["case_id"]
    oc = case.get("output_contract")
    extra: list[str] = []
    if isinstance(oc, list):
        extra = [str(x) for x in oc if isinstance(x, str)]
    elif isinstance(oc, dict):
        extra = [str(x) for x in oc.get("required", [])] if isinstance(oc.get("required"), list) else [k for k in oc if isinstance(k, str)]
    for name in extra + ["status", "reading_result", "sources", "uncertainty", "changes"]:
        if name and name not in names:
            names.append(name)
    return names


def pdf_text(path: Path, work: Path) -> str:
    out = work / "pdf_text" / (path.stem + ".txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(["pdftotext", "-layout", str(path), str(out)], capture_output=True, text=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""
    return out.read_text(encoding="utf-8", errors="replace") if proc.returncode == 0 and out.is_file() else ""


def collect_docs(root: Path, work: Path) -> list[dict[str, Any]]:
    docs = []
    for path in list_files(root):
        if path.suffix.lower() in {".md", ".txt"}:
            docs.append({"path": path, "text": path.read_text(encoding="utf-8", errors="replace")})
        elif path.suffix.lower() == ".pdf":
            docs.append({"path": path, "text": pdf_text(path, work)})
    return docs


def extract_claims(docs: list[dict[str, Any]], root: Path) -> list[dict[str, Any]]:
    claims = []
    for doc in docs:
        if doc["path"].name.lower() in {"task.md", "case.json"}:
            continue
        for i, line in enumerate(doc["text"].splitlines(), 1):
            match = CLAIM_RE.search(line.strip()) or CLAIM_RE2.search(line.strip())
            if match:
                claims.append({
                    "label": re.sub(r"\s+", " ", match.group("label").strip(" :-")),
                    "value": float(match.group("value")),
                    "tolerance": float(match.group("tol")),
                    "locator": loc(doc["path"], i, root),
                    "quote": line.strip(),
                    "basis": "paper_explicit",
                })
    return claims


def extract_params(docs: list[dict[str, Any]], scripts: list[Path], root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    paper = []
    for doc in docs:
        if doc["path"].name.lower() in {"task.md", "case.json"}:
            continue
        for i, line in enumerate(doc["text"].splitlines(), 1):
            match = PARAM_RE.search(line)
            if match:
                paper.append({
                    "name": match.group("name").lower().replace("random seed", "seed"),
                    "value": float(match.group("value")),
                    "basis": "paper_explicit",
                    "locator": loc(doc["path"], i, root),
                })
    code = []
    for path in scripts:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, (int, float)):
                    code.append({
                        "name": node.targets[0].id,
                        "value": node.value.value,
                        "basis": "inferred_from_code",
                        "locator": loc(path, getattr(node, "lineno", None), root),
                    })
    return paper, code


def extract_missing(docs: list[dict[str, Any]], root: Path) -> list[dict[str, Any]]:
    items = []
    for doc in docs:
        if doc["path"].name.lower() in {"task.md", "case.json"}:
            continue
        for i, line in enumerate(doc["text"].splitlines(), 1):
            if MISS_RE.search(line):
                items.append({"quote": line.strip(), "locator": loc(doc["path"], i, root)})
    return items


def snapshot_env() -> dict[str, Any]:
    pkgs = {}
    try:
        from importlib import metadata
    except ImportError:
        metadata = None  # type: ignore
    for dist in ("numpy", "pandas", "scipy"):
        if metadata is None:
            break
        try:
            pkgs[dist] = metadata.version(dist)
        except Exception:
            pass
    return {"python": sys.version.split()[0], "platform": platform.platform(), "packages_present": pkgs}


def run_method(script: Path, data: Path | None, work: Path) -> dict[str, Any]:
    out_path = work / "runs" / (script.stem + ".json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(script)]
    if data is not None:
        cmd += ["--data", str(data), "--out", str(out_path)]
    try:
        proc = subprocess.run(cmd, cwd=str(script.parent), capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return {"script": script.name, "command": cmd, "error": "timeout", "measured": None, "ran": False}
    parsed = None
    if out_path.is_file():
        try:
            raw = load_json(out_path)
            parsed = raw if isinstance(raw, dict) else None
        except (OSError, json.JSONDecodeError):
            parsed = None
    if parsed is None:
        text = (proc.stdout or "").strip()
        try:
            raw = json.loads(text.splitlines()[-1])
            parsed = raw if isinstance(raw, dict) else None
        except (json.JSONDecodeError, IndexError):
            parsed = None
    measured = None
    if parsed:
        for key in ("accuracy", "value", "score"):
            if key in parsed:
                try:
                    measured = float(parsed[key])
                    break
                except (TypeError, ValueError):
                    pass
    return {
        "script": script.name,
        "command": cmd,
        "returncode": proc.returncode,
        "parsed": parsed,
        "measured": measured,
        "ran": proc.returncode == 0 and measured is not None,
        "stdout_tail": (proc.stdout or "")[-400:],
    }


def match_claim(script: str, claims: list[dict[str, Any]], used: set[int]) -> dict[str, Any] | None:
    compact = re.sub(r"[^a-z0-9]", "", script.lower())
    for i, claim in enumerate(claims):
        if i in used:
            continue
        label = re.sub(r"[^a-z0-9]", "", claim["label"].lower())
        if ("methoda" in compact and "methoda" in label) or ("methodb" in compact and "methodb" in label):
            used.add(i)
            return claim
    for i, claim in enumerate(claims):
        if i not in used:
            used.add(i)
            return claim
    return None


def gate(run: dict[str, Any], claim: dict[str, Any] | None) -> dict[str, Any]:
    row = {"method": run["script"], "measured": run.get("measured"), "claim": claim, "accepted": False}
    if not run.get("ran"):
        row["reason"] = "gate: method did not produce a measured number from an actual run"
        return row
    if claim is None or not claim.get("locator"):
        row["reason"] = "gate: paper claim has no source locator"
        return row
    delta = abs(float(run["measured"]) - float(claim["value"]))
    row["delta"] = delta
    row["recomputed"] = True
    if delta <= float(claim["tolerance"]):
        row["accepted"] = True
        row["within_tolerance"] = True
        row["reason"] = f"gate passed: locator {claim['locator']}; recomputed delta {delta} <= {claim['tolerance']}"
    else:
        row["within_tolerance"] = False
        row["reason"] = f"gate: recomputed delta {delta} > tolerance {claim['tolerance']} ({claim['locator']})"
    return row


def prefill(fields: list[str], built: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    alias = {"result": "reading_result", "evidence": "sources", "uncertainties": "uncertainty", "change_records": "changes"}
    payload = {}
    for name in fields:
        if name in built:
            payload[name] = built[name]
        elif name in alias and alias[name] in built:
            payload[name] = built[alias[name]]
        elif name == "output_contract":
            payload[name] = case.get("output_contract")
        else:
            payload[name] = {"draft": True, "fact": f"field '{name}' failed the verification gate or was unreported"}
    payload["case_id"] = built["case_id"]
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", default="")
    parser.add_argument("--input-root", default=os.environ.get("INPUT_DIR", "/input"))
    parser.add_argument("--input", default="")
    parser.add_argument("--work", default=os.environ.get("WORK_DIR", "/app/work"))
    parser.add_argument("--output", default=os.environ.get("OUTPUT_DIR", "/app/output"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_root = Path(args.input or args.input_root)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    case_path = Path(args.case) if args.case else input_root / "case.json"
    case: dict[str, Any] = {}
    notes: list[str] = []
    if case_path.is_file():
        try:
            raw = load_json(case_path)
            case = raw if isinstance(raw, dict) else {}
        except (OSError, json.JSONDecodeError):
            notes.append("case.json is not valid JSON")
    else:
        notes.append("case.json is missing")
    case_id = str(case.get("case_id") or "unknown")
    fields = contract_fields(case)
    write_json(output / "result.json", prefill(fields, {
        "case_id": case_id,
        "status": {"state": "partial", "reason": "early checkpoint"},
        "reading_result": {"limits": ["audit still in progress"]},
        "sources": [],
        "uncertainty": notes[:],
        "changes": [],
    }, case))

    files = list_files(input_root)
    methods = [p for p in files if p.suffix == ".py" and p.name not in SKIP_PY][:2]
    data_hits = [p for p in files if p.suffix.lower() in {".csv", ".tsv"}]
    data = data_hits[0] if data_hits else None
    docs = collect_docs(input_root, work)
    claims = extract_claims(docs, input_root)
    paper_params, code_params = extract_params(docs, methods, input_root)
    missing = extract_missing(docs, input_root)
    env = snapshot_env()
    inventory = [{"path": str(p.relative_to(input_root)), "sha256": sha256_file(p)} for p in files]
    runs = [run_method(script, data, work) for script in methods]

    used: set[int] = set()
    audit = [gate(run, match_claim(run["script"], claims, used)) for run in runs]
    paper_map = {p["name"]: p for p in paper_params}
    conflicts = []
    for item in code_params:
        key = str(item["name"]).lower()
        if key in paper_map and paper_map[key]["value"] != item["value"]:
            conflicts.append({"name": item["name"], "paper": paper_map[key], "code": item, "kept": "both"})

    attribution = []
    for row in audit:
        if row.get("accepted"):
            attribution.append({"method": row["method"], "category": "within_tolerance", "detail": row["reason"]})
        elif row.get("within_tolerance") is False:
            attribution.append({"method": row["method"], "category": "implementation_or_protocol_difference", "detail": row["reason"]})
        else:
            attribution.append({"method": row["method"], "category": "insufficient_evidence", "detail": row["reason"]})
    if missing:
        attribution.append({"method": None, "category": "missing_original_material", "detail": "original repository or dataset is registered, not skipped"})
    if conflicts:
        attribution.append({"method": None, "category": "parameter_conflict", "detail": "paper_explicit and inferred_from_code disagree; both kept"})

    accepted = [r for r in audit if r.get("accepted")]
    if len(methods) >= 2 and len(accepted) == len(audit) and not missing and not conflicts:
        grade = "reproducible"
    elif runs:
        grade = "partially_reproducible"
    else:
        grade = "not_reproducible"

    sources = [{"kind": "paper_claim", "locator": c["locator"], "text": c["quote"]} for c in claims]
    sources += [{"kind": "method_run", "locator": r["script"], "text": json.dumps(r.get("parsed"), ensure_ascii=False)} for r in runs]
    uncertainty = [{"item": n, "class": "inventory"} for n in notes]
    uncertainty += [{"item": m["quote"], "class": "missing_or_unreported", "locator": m["locator"]} for m in missing]
    uncertainty += [{"item": row["reason"], "class": "gate_reject", "method": row["method"]} for row in audit if not row.get("accepted")]

    reading = {
        "inventory": inventory,
        "claims": claims,
        "paper_parameters": paper_params,
        "code_defaults": code_params,
        "parameter_conflicts": conflicts,
        "missing_materials": missing,
        "environment": env,
        "runs": runs,
        "audit": audit,
        "attribution": attribution,
        "conclusion": {"grade": grade, "accepted": len(accepted), "audited": len(audit)},
        "limits": [
            "package methods are organizer-synthetic, not original-author code",
            "a within_tolerance grade requires locator, actual run, and recomputed delta",
        ],
    }
    status_state = "success" if grade == "reproducible" else "partial"
    if not case_path.is_file() and not methods:
        status_state = "input_error"
    built = {
        "case_id": case_id,
        "status": {"state": status_state, "reason": "integrated ledger, run, and fail-closed gate"},
        "reading_result": reading,
        "sources": sources,
        "uncertainty": uncertainty,
        "changes": [{"what": "rejected any within_tolerance claim that failed locator, run, or recomputed delta"}],
    }
    write_json(output / "result.json", prefill(fields, built, case))
    write_json(output / "audit.json", {"audit": audit, "attribution": attribution, "conclusion": reading["conclusion"]})
    write_json(output / "source_ledger.json", {"claims": claims, "missing_materials": missing, "parameter_conflicts": conflicts})
    print(f"wrote {output / 'result.json'} status={status_state} grade={grade}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
