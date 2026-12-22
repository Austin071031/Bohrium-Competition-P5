#!/usr/bin/env python3
"""Downstream execution and tolerance comparison for candidate methods.

Focus: actually run the package methods, snapshot the real environment,
keep stdout/stderr, and compare measured metrics with pre-declared
tolerances. This skill does not rebuild a parameter provenance ledger.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

NUM = r"[-+]?(?:\d+\.\d+|\d+|\.\d+)(?:[eE][-+]?\d+)?"
CLAIM_RE = re.compile(
    rf"(?P<label>.*?)(?P<value>{NUM})\s*,\s*tolerance\s*(?P<tol>{NUM})\s*$",
    re.I,
)
CLAIM_RE2 = re.compile(rf"(?P<label>.*?)(?P<value>{NUM})\s*(?:±|\+/-)\s*(?P<tol>{NUM})", re.I)
SKIP_PY = {"setup.py", "conftest.py"}
TIMEOUT = 60


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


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
        if isinstance(oc.get("required"), list):
            extra = [str(x) for x in oc["required"] if isinstance(x, str)]
        else:
            extra = [k for k in oc.keys() if isinstance(k, str)]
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


def collect_text(input_root: Path, work: Path) -> str:
    chunks = []
    for path in list_files(input_root):
        if path.suffix.lower() in {".md", ".txt"}:
            chunks.append(path.read_text(encoding="utf-8", errors="replace"))
        elif path.suffix.lower() == ".pdf":
            chunks.append(pdf_text(path, work))
    return "\n".join(chunks)


def extract_claims(text: str) -> list[dict[str, Any]]:
    claims = []
    for i, line in enumerate(text.splitlines(), 1):
        match = CLAIM_RE.search(line.strip()) or CLAIM_RE2.search(line.strip())
        if not match:
            continue
        claims.append({
            "label": re.sub(r"\s+", " ", match.group("label").strip(" :-")),
            "value": float(match.group("value")),
            "tolerance": float(match.group("tol")),
            "line": i,
            "quote": line.strip(),
        })
    return claims


def snapshot_env() -> dict[str, Any]:
    pkgs = {}
    try:
        from importlib import metadata
    except ImportError:
        metadata = None  # type: ignore
    for dist, key in (("numpy", "numpy"), ("pandas", "pandas"), ("scipy", "scipy"), ("scikit-learn", "sklearn")):
        if metadata is None:
            break
        try:
            pkgs[key] = metadata.version(dist)
        except Exception:
            pass
    return {
        "python": sys.version.split()[0],
        "executable": sys.executable,
        "platform": platform.platform(),
        "packages_present": pkgs,
    }


def parse_output(stdout: str, out_path: Path) -> dict[str, Any] | None:
    if out_path.is_file():
        try:
            raw = load_json(out_path)
            if isinstance(raw, dict):
                return raw
        except (OSError, json.JSONDecodeError):
            pass
    text = (stdout or "").strip()
    for chunk in reversed(text.splitlines() or [text]):
        chunk = chunk.strip()
        if chunk.startswith("{") and chunk.endswith("}"):
            try:
                raw = json.loads(chunk)
                if isinstance(raw, dict):
                    return raw
            except json.JSONDecodeError:
                continue
    match = re.search(rf"(accuracy|score|value)\s*[:=]\s*({NUM})", text, re.I)
    if match:
        return {"metric": match.group(1), "value": float(match.group(2))}
    return None


def numeric_value(parsed: dict[str, Any] | None) -> float | None:
    if not parsed:
        return None
    for key in ("accuracy", "value", "score", "metric_value"):
        if key in parsed:
            try:
                return float(parsed[key])
            except (TypeError, ValueError):
                pass
    return None


def run_one(script: Path, data: Path | None, work: Path) -> dict[str, Any]:
    out_path = work / "runs" / (script.stem + ".json")
    log_path = work / "runs" / (script.stem + ".log")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(script)]
    if data is not None:
        cmd += ["--data", str(data), "--out", str(out_path)]
    t0 = time.time()
    retried = False
    try:
        proc = subprocess.run(cmd, cwd=str(script.parent), capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return {"script": script.name, "command": cmd, "error": f"timeout after {TIMEOUT}s", "parsed": None}
    parsed = parse_output(proc.stdout, out_path)
    if proc.returncode != 0 and parsed is None:
        retried = True
        cmd = [sys.executable, str(script)]
        proc = subprocess.run(cmd, cwd=str(script.parent), capture_output=True, text=True, timeout=TIMEOUT)
        parsed = parse_output(proc.stdout, out_path)
    log_path.write_text(
        f"command: {cmd}\nreturncode: {proc.returncode}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}\n",
        encoding="utf-8",
    )
    return {
        "script": script.name,
        "command": cmd,
        "returncode": proc.returncode,
        "seconds": round(time.time() - t0, 3),
        "retried_without_flags": retried,
        "parsed": parsed,
        "measured": numeric_value(parsed),
        "log": str(log_path),
        "stdout_tail": (proc.stdout or "")[-800:],
        "stderr_tail": (proc.stderr or "")[-400:],
    }


def match_claim(script: str, claims: list[dict[str, Any]], used: set[int]) -> dict[str, Any] | None:
    compact = re.sub(r"[^a-z0-9]", "", script.lower())
    for i, claim in enumerate(claims):
        if i in used:
            continue
        label = re.sub(r"[^a-z0-9]", "", claim["label"].lower())
        if compact[:7] in label or "methoda" in compact and "methoda" in label or "methodb" in compact and "methodb" in label:
            used.add(i)
            return claim
    for i, claim in enumerate(claims):
        if i not in used:
            used.add(i)
            return claim
    return None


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
            payload[name] = {"draft": True, "fact": f"field '{name}' was not produced by the run"}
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
        "reading_result": {"limits": ["methods have not finished"]},
        "sources": [],
        "uncertainty": notes[:],
        "changes": [],
    }, case))

    files = list_files(input_root)
    methods = [p for p in files if p.suffix == ".py" and p.name not in SKIP_PY][:2]
    data_hits = [p for p in files if p.suffix.lower() in {".csv", ".tsv"}]
    data = data_hits[0] if data_hits else None
    claims = extract_claims(collect_text(input_root, work))
    env = snapshot_env()
    write_json(output / "environment.json", env)

    changes = []
    if data is not None:
        changes.append({"what": "passed discovered tabular data via --data/--out", "data": data.name})
    runs = [run_one(script, data, work) for script in methods]
    used: set[int] = set()
    comparisons = []
    for run in runs:
        claim = match_claim(run["script"], claims, used)
        row = {"method": run["script"], "measured": run.get("measured"), "claim": claim, "command": run.get("command")}
        if run.get("measured") is None:
            row["within_tolerance"] = None
            row["reason"] = run.get("error") or "no numeric output parsed"
        elif claim is None:
            row["within_tolerance"] = None
            row["reason"] = "no pre-declared tolerance found in materials"
        else:
            delta = abs(run["measured"] - claim["value"])
            row["delta"] = delta
            row["within_tolerance"] = delta <= claim["tolerance"]
            row["reason"] = f"abs({run['measured']} - {claim['value']}) = {delta} vs tolerance {claim['tolerance']}"
        comparisons.append(row)

    write_json(output / "comparison.json", comparisons)
    sources = [{"kind": "method_run", "locator": r.get("log") or r["script"], "text": json.dumps(r.get("parsed"), ensure_ascii=False)} for r in runs]
    sources += [{"kind": "paper_claim", "locator": f"materials:{c['line']}", "text": c["quote"]} for c in claims]
    uncertainty = [{"item": n, "class": "inventory"} for n in notes]
    if len(methods) < 2:
        uncertainty.append({"item": f"found {len(methods)} candidate method(s); two were expected", "class": "incomplete_run"})
    if not claims:
        uncertainty.append({"item": "no pre-declared metric and tolerance extracted", "class": "unreported"})
    limits = ["environment snapshot is the actual runtime, not a reconstructed author environment"]
    if any(r.get("within_tolerance") is False for r in comparisons):
        limits.append("at least one measured metric is outside the pre-declared tolerance")
    if any(r.get("within_tolerance") is None for r in comparisons):
        limits.append("at least one method could not be compared")

    reading = {
        "environment": env,
        "runs": [{k: r[k] for k in ("script", "command", "returncode", "seconds", "retried_without_flags", "measured", "parsed") if k in r} for r in runs],
        "comparisons": comparisons,
        "limits": limits,
    }
    ok = comparisons and all(r.get("within_tolerance") is True for r in comparisons) and len(methods) >= 2
    status_state = "success" if ok else "partial"
    if not case_path.is_file() and not methods:
        status_state = "input_error"
    built = {
        "case_id": case_id,
        "status": {"state": status_state, "reason": "execution and tolerance comparison"},
        "reading_result": reading,
        "sources": sources,
        "uncertainty": uncertainty,
        "changes": changes,
    }
    write_json(output / "result.json", prefill(fields, built, case))
    print(f"wrote {output / 'result.json'} status={status_state} runs={len(runs)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
