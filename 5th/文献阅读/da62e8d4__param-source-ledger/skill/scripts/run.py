#!/usr/bin/env python3
"""Upstream source ledger for paper numerical-method verification.

Every paper claim, code default, and missing original material is recorded
with a locator. Code defaults stay inferred_from_code. Measured package
outputs are observations, not paper facts. A comparison is kept only when
the claim already has a source locator.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

NUM = r"[-+]?(?:\d+\.\d+|\d+|\.\d+)(?:[eE][-+]?\d+)?"
CLAIM_RE = re.compile(
    rf"(?P<label>.*?)(?P<value>{NUM})\s*,\s*tolerance\s*(?P<tol>{NUM})\s*$",
    re.I,
)
CLAIM_RE2 = re.compile(
    rf"(?P<label>.*?)(?P<value>{NUM})\s*(?:±|\+/-)\s*(?P<tol>{NUM})",
    re.I,
)
MISS_RE = re.compile(
    r"(not bundled|not provided|is missing|are missing|requires application|"
    r"not reported|unavailable|does not include)",
    re.I,
)
PARAM_RE = re.compile(
    rf"\b(?P<name>alpha|seed|random seed|learning rate|lr|n_estimators|max_depth)"
    rf"\s*[:=]\s*(?P<value>{NUM})",
    re.I,
)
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
    out = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            out.append(path)
    return out


def pdf_text(path: Path, work: Path) -> str:
    out = work / "pdf_text" / (path.stem + ".txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ["pdftotext", "-layout", str(path), str(out)],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return ""
    if proc.returncode == 0 and out.is_file():
        return out.read_text(encoding="utf-8", errors="replace")
    return ""


def contract_fields(case: dict[str, Any]) -> list[str]:
    names: list[str] = ["case_id"]
    oc = case.get("output_contract")
    extra: list[str] = []
    if isinstance(oc, list):
        extra = [str(x) for x in oc if isinstance(x, str)]
    elif isinstance(oc, dict):
        if isinstance(oc.get("required"), list):
            extra = [str(x) for x in oc["required"] if isinstance(x, str)]
        elif isinstance(oc.get("fields"), list):
            extra = [str(x) if isinstance(x, str) else str(x.get("name") or x.get("field") or "") for x in oc["fields"]]
        else:
            extra = [k for k in oc.keys() if isinstance(k, str)]
    for name in extra + ["status", "reading_result", "sources", "uncertainty", "changes"]:
        if name and name not in names:
            names.append(name)
    return names


def collect_docs(input_root: Path, work: Path) -> list[dict[str, Any]]:
    docs = []
    for path in list_files(input_root):
        suf = path.suffix.lower()
        if suf in {".md", ".txt", ".rst"}:
            docs.append({"path": path, "text": path.read_text(encoding="utf-8", errors="replace")})
        elif suf == ".pdf":
            docs.append({"path": path, "text": pdf_text(path, work)})
        elif suf == ".json" and path.name != "case.json":
            try:
                raw = load_json(path)
            except (OSError, json.JSONDecodeError):
                continue
            docs.append({"path": path, "text": json.dumps(raw, ensure_ascii=False, indent=2), "data": raw})
    return docs


def extract_claims(docs: list[dict[str, Any]], root: Path) -> list[dict[str, Any]]:
    claims = []
    for doc in docs:
        if doc["path"].name.lower() in {"task.md", "case.json"}:
            continue
        for i, line in enumerate((doc.get("text") or "").splitlines(), 1):
            match = CLAIM_RE.search(line.strip()) or CLAIM_RE2.search(line.strip())
            if not match:
                continue
            claims.append({
                "label": re.sub(r"\s+", " ", match.group("label").strip(" :-")),
                "value": float(match.group("value")),
                "tolerance": float(match.group("tol")),
                "basis": "paper_explicit",
                "locator": loc(doc["path"], i, root),
                "quote": line.strip(),
            })
    return claims


def extract_paper_params(docs: list[dict[str, Any]], root: Path) -> list[dict[str, Any]]:
    params = []
    for doc in docs:
        if doc["path"].name.lower() in {"task.md", "case.json"}:
            continue
        for i, line in enumerate((doc.get("text") or "").splitlines(), 1):
            match = PARAM_RE.search(line)
            if not match:
                continue
            name = match.group("name").lower().replace("random seed", "seed")
            params.append({
                "name": name,
                "value": float(match.group("value")),
                "basis": "paper_explicit",
                "locator": loc(doc["path"], i, root),
                "quote": line.strip(),
            })
    return params


def extract_code_defaults(scripts: list[Path], root: Path) -> list[dict[str, Any]]:
    params = []
    for path in scripts:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, (int, float, str)):
                    params.append({
                        "name": node.targets[0].id,
                        "value": node.value.value,
                        "basis": "inferred_from_code",
                        "locator": loc(path, getattr(node, "lineno", None), root),
                    })
    return params


def extract_missing(docs: list[dict[str, Any]], files: list[Path], root: Path) -> list[dict[str, Any]]:
    packed = {p.name.lower() for p in files}
    items = []
    for doc in docs:
        if doc["path"].name.lower() in {"task.md", "case.json"}:
            continue
        for i, line in enumerate((doc.get("text") or "").splitlines(), 1):
            if not MISS_RE.search(line):
                continue
            items.append({
                "quote": line.strip(),
                "locator": loc(doc["path"], i, root),
                "present_in_package": any(name in line.lower() for name in packed if name.endswith((".py", ".csv", ".pdf"))),
            })
    return items


def candidate_methods(files: list[Path]) -> list[Path]:
    pys = [p for p in files if p.suffix == ".py" and p.name not in SKIP_PY]
    return pys[:2]


def find_data(files: list[Path]) -> Path | None:
    for suf in (".csv", ".tsv"):
        hits = [p for p in files if p.suffix.lower() == suf]
        if hits:
            return hits[0]
    return None


def run_method(script: Path, data: Path | None, work: Path) -> dict[str, Any]:
    out_path = work / "runs" / (script.stem + ".json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(script)]
    if data is not None:
        cmd += ["--data", str(data), "--out", str(out_path)]
    try:
        proc = subprocess.run(cmd, cwd=str(script.parent), capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return {"script": str(script), "error": "timeout", "parsed": None}
    parsed = None
    if out_path.is_file():
        try:
            raw = load_json(out_path)
            if isinstance(raw, dict):
                parsed = raw
        except (OSError, json.JSONDecodeError):
            parsed = None
    if parsed is None:
        text = (proc.stdout or "").strip()
        for chunk in reversed(text.splitlines() or [text]):
            chunk = chunk.strip()
            if chunk.startswith("{") and chunk.endswith("}"):
                try:
                    raw = json.loads(chunk)
                    if isinstance(raw, dict):
                        parsed = raw
                        break
                except json.JSONDecodeError:
                    pass
    if proc.returncode != 0 and parsed is None and data is not None:
        proc = subprocess.run([sys.executable, str(script)], cwd=str(script.parent), capture_output=True, text=True, timeout=60)
        text = (proc.stdout or "").strip()
        try:
            raw = json.loads(text.splitlines()[-1])
            if isinstance(raw, dict):
                parsed = raw
        except (json.JSONDecodeError, IndexError):
            parsed = None
    value = None
    if parsed:
        for key in ("accuracy", "value", "score", "metric_value"):
            if key in parsed:
                try:
                    value = float(parsed[key])
                    break
                except (TypeError, ValueError):
                    pass
    return {
        "script": script.name,
        "returncode": proc.returncode,
        "parsed": parsed,
        "measured": value,
        "kind": "package_observation",
        "stdout_tail": (proc.stdout or "")[-500:],
        "stderr_tail": (proc.stderr or "")[-300:],
    }


def match_claim(script_name: str, claims: list[dict[str, Any]], used: set[int]) -> dict[str, Any] | None:
    compact = re.sub(r"[^a-z0-9]", "", script_name.lower())
    for i, claim in enumerate(claims):
        if i in used:
            continue
        label = re.sub(r"[^a-z0-9]", "", (claim.get("label") or "").lower())
        if compact and (compact in label or label in compact or script_name.split(".")[0].replace("_", "") in label):
            used.add(i)
            return claim
    for i, claim in enumerate(claims):
        if i not in used:
            used.add(i)
            return claim
    return None


def prefill(fields: list[str], built: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    alias = {
        "result": "reading_result",
        "evidence": "sources",
        "uncertainties": "uncertainty",
        "change_records": "changes",
    }
    payload: dict[str, Any] = {}
    for name in fields:
        if name in built:
            payload[name] = built[name]
        elif name in alias and alias[name] in built:
            payload[name] = built[alias[name]]
        elif name == "output_contract":
            payload[name] = case.get("output_contract")
        else:
            payload[name] = {"draft": True, "fact": f"field '{name}' was not determined from source materials"}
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
    case_id = str(case.get("case_id") or case.get("id") or "unknown")
    fields = contract_fields(case)
    write_json(output / "result.json", prefill(fields, {
        "case_id": case_id,
        "status": {"state": "partial", "reason": "early checkpoint"},
        "reading_result": {"limits": ["ledger still in progress"]},
        "sources": [],
        "uncertainty": notes[:],
        "changes": [],
    }, case))

    files = list_files(input_root)
    inventory = [{"path": str(p.relative_to(input_root)), "sha256": sha256_file(p), "bytes": p.stat().st_size} for p in files]
    docs = collect_docs(input_root, work)
    claims = extract_claims(docs, input_root)
    paper_params = extract_paper_params(docs, input_root)
    methods = candidate_methods(files)
    code_params = extract_code_defaults(methods, input_root)
    missing = extract_missing(docs, files, input_root)
    data = find_data(files)
    runs = [run_method(script, data, work) for script in methods]

    conflicts = []
    paper_map = {p["name"].lower(): p for p in paper_params}
    for item in code_params:
        key = str(item["name"]).lower()
        if key in paper_map and paper_map[key]["value"] != item["value"]:
            conflicts.append({
                "name": item["name"],
                "paper": paper_map[key],
                "code": item,
                "kept": "both",
            })

    used: set[int] = set()
    observations = []
    for run in runs:
        claim = match_claim(run["script"], claims, used)
        row = {
            "method": run["script"],
            "measured": run.get("measured"),
            "claim": claim,
            "kind": "package_observation",
        }
        if claim is None:
            row["comparable"] = False
            row["reason"] = "no paper claim with a source locator"
        elif run.get("measured") is None:
            row["comparable"] = False
            row["reason"] = "method produced no numeric observation"
        else:
            delta = abs(run["measured"] - claim["value"])
            row["delta"] = delta
            row["comparable"] = True
            row["within_tolerance"] = delta <= claim["tolerance"]
            row["reason"] = f"locator {claim['locator']}; abs delta {delta} vs tolerance {claim['tolerance']}"
        observations.append(row)

    sources = [{"kind": "paper_claim", "locator": c["locator"], "text": c["quote"]} for c in claims]
    sources += [{"kind": "inventory", "locator": item["path"], "text": item["sha256"]} for item in inventory]
    uncertainty = [{"item": n, "class": "inventory"} for n in notes]
    uncertainty += [{"item": m["quote"], "class": "missing_or_unreported", "locator": m["locator"]} for m in missing]
    if not claims:
        uncertainty.append({"item": "no paper claim with value and tolerance was located", "class": "unreported"})
    limits = [
        "package candidate methods are organizer-synthetic, not original-author code",
        "measured numbers are package observations, not paper facts",
    ]
    if missing:
        limits.append("original repository or dataset is missing and is registered")
    if conflicts:
        limits.append("paper and code defaults conflict; both values are kept")

    reading = {
        "inventory": inventory,
        "claims": claims,
        "paper_parameters": paper_params,
        "code_defaults": code_params,
        "parameter_conflicts": conflicts,
        "missing_materials": missing,
        "observations": observations,
        "limits": limits,
    }
    status_state = "partial" if missing or conflicts or any(not r.get("comparable") or r.get("within_tolerance") is False for r in observations) or len(methods) < 2 else "success"
    if not case_path.is_file() and not methods:
        status_state = "input_error"
    built = {
        "case_id": case_id,
        "status": {"state": status_state, "reason": "source ledger with honest limits"},
        "reading_result": reading,
        "sources": sources,
        "uncertainty": uncertainty,
        "changes": [{"what": "kept paper_explicit and inferred_from_code values side by side"}],
    }
    payload = prefill(fields, built, case)
    write_json(output / "result.json", payload)
    write_json(output / "source_ledger.json", reading)
    write_json(work / "source_ledger.json", reading)
    print(f"wrote {output / 'result.json'} status={status_state} claims={len(claims)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
