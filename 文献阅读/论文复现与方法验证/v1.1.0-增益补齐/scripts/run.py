#!/usr/bin/env python3
"""Run packaged methods, then restore parameters, attribute gaps, and grade.

Keeps the parent execution path: actually run up to two candidate scripts,
snapshot the real environment, and compare measured metrics with
pre-declared tolerances. Adds an executable parameter table, missing-material
checklist, file:line locators, log-backed attribution, and a graded conclusion.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import shutil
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
PARAM_RE = re.compile(
    rf"\b(?P<name>alpha|seed|random seed|learning rate|lr|n_estimators|max_depth)"
    rf"\s*[:=]\s*(?P<value>{NUM})",
    re.I,
)
MISS_RE = re.compile(
    r"(not bundled|not provided|is missing|are missing|requires application|"
    r"not reported|unavailable|does not include)",
    re.I,
)
SKIP_PY = {"setup.py", "conftest.py"}
TIMEOUT = 60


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
            docs.append({"path": path, "text": json.dumps(raw, ensure_ascii=False, indent=2)})
    return docs


def extract_claims(docs: list[dict[str, Any]], root: Path) -> list[dict[str, Any]]:
    claims = []
    for doc in docs:
        if doc["path"].name.lower() == "case.json":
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


def norm_param(name: str) -> str:
    return name.lower().replace("random seed", "seed").replace(" ", "_")


def extract_paper_params(docs: list[dict[str, Any]], root: Path) -> list[dict[str, Any]]:
    params = []
    for doc in docs:
        if doc["path"].name.lower() in {"task.md", "case.json"}:
            continue
        for i, line in enumerate((doc.get("text") or "").splitlines(), 1):
            match = PARAM_RE.search(line)
            if not match:
                continue
            params.append({
                "name": norm_param(match.group("name")),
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
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, (int, float)):
                    params.append({
                        "name": norm_param(node.targets[0].id),
                        "raw_name": node.targets[0].id,
                        "value": node.value.value,
                        "basis": "inferred_from_code",
                        "locator": loc(path, getattr(node, "lineno", None), root),
                    })
    return params


def build_parameter_table(paper_params: list[dict[str, Any]], code_params: list[dict[str, Any]]) -> list[dict[str, Any]]:
    paper_map: dict[str, dict[str, Any]] = {}
    for item in paper_params:
        paper_map.setdefault(item["name"], item)
    code_map: dict[str, dict[str, Any]] = {}
    for item in code_params:
        code_map.setdefault(item["name"], item)
    names = sorted(set(paper_map) | set(code_map))
    rows = []
    for name in names:
        paper = paper_map.get(name)
        code = code_map.get(name)
        conflict = bool(paper and code and paper["value"] != code["value"])
        chosen = paper or code
        rows.append({
            "name": name,
            "paper": paper,
            "code": code,
            "conflict": conflict,
            "executable_value": None if chosen is None else chosen["value"],
            "executable_basis": None if chosen is None else chosen["basis"],
            "kept": "both" if conflict else "single",
        })
    return rows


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
                "status": "missing",
            })
    return items


def candidate_methods(files: list[Path]) -> list[Path]:
    pys = [p for p in files if p.suffix == ".py" and p.name not in SKIP_PY]
    named = [p for p in pys if p.name.lower().startswith("method")]
    rest = [p for p in pys if p not in named]
    return (named + rest)[:2]


def snapshot_env(paper_params: list[dict[str, Any]]) -> dict[str, Any]:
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
    seed = next((p for p in paper_params if p["name"] == "seed"), None)
    return {
        "python": sys.version.split()[0],
        "executable": sys.executable,
        "platform": platform.platform(),
        "packages_present": pkgs,
        "paper_seed": None if seed is None else {"value": seed["value"], "locator": seed["locator"]},
        "seed_applied": False,
        "seed_note": "paper seed is recorded; candidate scripts were not rewritten to inject it",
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


def attribute(comparisons: list[dict[str, Any]], missing: list[dict[str, Any]], table: list[dict[str, Any]], env: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for row in comparisons:
        if row.get("within_tolerance") is True:
            rows.append({
                "method": row["method"],
                "category": "within_tolerance",
                "detail": row.get("reason"),
                "log": row.get("log"),
                "claim_locator": (row.get("claim") or {}).get("locator"),
            })
        elif row.get("within_tolerance") is False:
            rows.append({
                "method": row["method"],
                "category": "implementation_or_protocol_difference",
                "detail": row.get("reason"),
                "log": row.get("log"),
                "claim_locator": (row.get("claim") or {}).get("locator"),
            })
        else:
            rows.append({
                "method": row["method"],
                "category": "insufficient_evidence",
                "detail": row.get("reason"),
                "log": row.get("log"),
            })
    if missing:
        rows.append({
            "method": None,
            "category": "missing_original_material",
            "detail": "original repository or dataset is registered, not skipped",
            "locators": [m["locator"] for m in missing],
        })
    conflicts = [r for r in table if r.get("conflict")]
    if conflicts:
        rows.append({
            "method": None,
            "category": "parameter_conflict",
            "detail": "paper_explicit and inferred_from_code disagree; both kept",
            "names": [r["name"] for r in conflicts],
        })
    if env.get("paper_seed") and not env.get("seed_applied"):
        rows.append({
            "method": None,
            "category": "environment",
            "detail": "paper seed recorded; runtime did not rewrite candidate scripts to apply it",
            "locator": env["paper_seed"]["locator"],
        })
    return rows


def grade_conclusion(methods: list[Path], comparisons: list[dict[str, Any]], missing: list[dict[str, Any]], table: list[dict[str, Any]]) -> dict[str, Any]:
    compared = [r for r in comparisons if r.get("within_tolerance") is not None]
    all_in = bool(compared) and all(r.get("within_tolerance") is True for r in compared) and len(methods) >= 2
    conflicts = [r for r in table if r.get("conflict")]
    if not methods:
        grade = "not_reproducible"
    elif all_in and not missing and not conflicts:
        grade = "reproducible"
    elif compared:
        grade = "partially_reproducible"
    else:
        grade = "not_reproducible"
    return {
        "grade": grade,
        "methods_run": len(methods),
        "compared": len(compared),
        "within_tolerance": sum(1 for r in compared if r.get("within_tolerance") is True),
        "missing_materials": len(missing),
        "parameter_conflicts": len(conflicts),
    }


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
    methods = candidate_methods(files)
    data_hits = [p for p in files if p.suffix.lower() in {".csv", ".tsv"}]
    data = data_hits[0] if data_hits else None
    docs = collect_docs(input_root, work)
    claims = extract_claims(docs, input_root)
    paper_params = extract_paper_params(docs, input_root)
    code_params = extract_code_defaults(methods, input_root)
    table = build_parameter_table(paper_params, code_params)
    missing = extract_missing(docs, files, input_root)
    env = snapshot_env(paper_params)
    if data is not None:
        env["data_file"] = data.name
        env["data_sha256"] = sha256_file(data)
    write_json(output / "environment.json", env)

    changes = []
    if data is not None:
        changes.append({"what": "passed discovered tabular data via --data/--out", "data": data.name})
    runs = [run_one(script, data, work) for script in methods]
    used: set[int] = set()
    comparisons = []
    out_runs = output / "runs"
    out_runs.mkdir(parents=True, exist_ok=True)
    for run in runs:
        claim = match_claim(run["script"], claims, used)
        log_src = Path(run["log"]) if run.get("log") else None
        log_dst = None
        if log_src and log_src.is_file():
            log_dst = out_runs / log_src.name
            shutil.copy2(log_src, log_dst)
            run["log"] = f"runs/{log_dst.name}"
        row = {
            "method": run["script"],
            "measured": run.get("measured"),
            "claim": claim,
            "command": run.get("command"),
            "log": run.get("log"),
        }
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

    attribution = attribute(comparisons, missing, table, env)
    conclusion = grade_conclusion(methods, comparisons, missing, table)
    write_json(output / "comparison.json", comparisons)
    write_json(output / "parameter_table.json", table)
    write_json(output / "attribution.json", attribution)
    write_json(output / "report.json", {
        "environment": env,
        "parameter_table": table,
        "missing_materials": missing,
        "comparisons": comparisons,
        "attribution": attribution,
        "conclusion": conclusion,
    })

    sources = [{"kind": "paper_claim", "locator": c["locator"], "text": c["quote"]} for c in claims]
    sources += [{"kind": "paper_parameter", "locator": p["locator"], "text": p["quote"]} for p in paper_params]
    sources += [{"kind": "code_default", "locator": p["locator"], "text": f"{p.get('raw_name', p['name'])}={p['value']}"} for p in code_params]
    sources += [{"kind": "missing_material", "locator": m["locator"], "text": m["quote"]} for m in missing]
    sources += [{"kind": "method_run", "locator": r.get("log") or r["script"], "text": json.dumps(r.get("parsed"), ensure_ascii=False)} for r in runs]
    uncertainty = [{"item": n, "class": "inventory"} for n in notes]
    if len(methods) < 2:
        uncertainty.append({"item": f"found {len(methods)} candidate method(s); two were expected", "class": "incomplete_run"})
    if not claims:
        uncertainty.append({"item": "no pre-declared metric and tolerance extracted", "class": "unreported"})
    uncertainty += [{"item": m["quote"], "class": "missing_or_unreported", "locator": m["locator"]} for m in missing]
    limits = ["environment snapshot is the actual runtime, not a reconstructed author environment"]
    if any(r.get("within_tolerance") is False for r in comparisons):
        limits.append("at least one measured metric is outside the pre-declared tolerance")
    if any(r.get("within_tolerance") is None for r in comparisons):
        limits.append("at least one method could not be compared")
    if missing:
        limits.append("original materials declared missing stay registered")
    if any(r.get("conflict") for r in table):
        limits.append("paper and code parameter values disagree; both kept")

    reading = {
        "environment": env,
        "runs": [{k: r[k] for k in ("script", "command", "returncode", "seconds", "retried_without_flags", "measured", "parsed", "log") if k in r} for r in runs],
        "comparisons": comparisons,
        "claims": claims,
        "parameter_table": table,
        "missing_materials": missing,
        "attribution": attribution,
        "conclusion": conclusion,
        "limits": limits,
    }
    ok = conclusion["grade"] == "reproducible"
    status_state = "success" if ok else "partial"
    if not case_path.is_file() and not methods:
        status_state = "input_error"
    built = {
        "case_id": case_id,
        "status": {"state": status_state, "reason": "execution, parameter restore, tolerance comparison, attribution, and graded conclusion"},
        "reading_result": reading,
        "sources": sources,
        "uncertainty": uncertainty,
        "changes": changes,
    }
    write_json(output / "result.json", prefill(fields, built, case))
    print(f"wrote {output / 'result.json'} status={status_state} grade={conclusion['grade']} runs={len(runs)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
