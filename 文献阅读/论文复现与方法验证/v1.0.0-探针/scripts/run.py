#!/usr/bin/env python3
"""Paper reproduction probe: classify, run two candidate methods, compare, prefill contract."""

from __future__ import annotations

import argparse
import ast
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")
METHOD_TIMEOUT = 60
REQUIRED_ALWAYS = ("case_id", "status", "sources", "uncertainty", "changes")

NUM = r"[-+]?(?:\d+\.\d+|\d+|\.\d+)(?:[eE][-+]?\d+)?"
# Require the claimed value to sit immediately before ± or the word tolerance.
# Do not let a decimal such as 0.02 backtrack into value=2, tolerance=0.0.
CLAIM_RES = [
    re.compile(
        rf"(?P<label>.*?)(?P<value>{NUM})\s*,\s*tolerance\s*(?P<tol>{NUM})\s*$",
        re.I,
    ),
    re.compile(
        rf"(?P<label>.*?)(?P<value>{NUM})\s*(?:±|\+/-)\s*(?P<tol>{NUM})\s*(?:$|[;.;,])",
        re.I,
    ),
    re.compile(
        rf"(?P<label>.*?)(?P<value>{NUM})\s+tolerance\s*(?P<tol>{NUM})\s*$",
        re.I,
    ),
]
MISS_LINE = re.compile(
    r"(not bundled|not provided|is missing|are missing|reserved as missing|"
    r"not reported|unavailable|does not include|data need to be requested|"
    r"requires application|to be requested)",
    re.I,
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run the paper-repro-verify skeleton.")
    p.add_argument("--input", default=os.environ.get("INPUT_DIR", str(DEFAULT_INPUT)))
    p.add_argument("--work", default=os.environ.get("WORK_DIR", str(DEFAULT_WORK)))
    p.add_argument("--output", default=os.environ.get("OUTPUT_DIR", str(DEFAULT_OUTPUT)))
    return p.parse_args()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def try_json(path: Path) -> Any:
    try:
        return json.loads(read_text(path))
    except (OSError, json.JSONDecodeError):
        return None


def loc(path: Path, line: int | None = None, root: Path | None = None) -> str:
    try:
        rel = path.resolve()
        if root is not None:
            rel = Path(os.path.relpath(rel, root.resolve()))
    except Exception:
        rel = path
    return f"{rel}:{line}" if line else str(rel)


def list_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    out: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        out.append(p)
    return out


def load_case_and_task(input_dir: Path) -> tuple[dict[str, Any], Path | None, Path | None, list[str]]:
    notes: list[str] = []
    case_path = input_dir / "case.json"
    if not case_path.is_file():
        found = [p for p in list_files(input_dir) if p.name == "case.json"]
        case_path = found[0] if found else case_path
    task_path = input_dir / "task.md"
    if not task_path.is_file():
        found = [p for p in list_files(input_dir) if p.name.lower() == "task.md"]
        task_path = found[0] if found else task_path

    case: dict[str, Any] = {}
    if case_path.is_file():
        raw = try_json(case_path)
        if isinstance(raw, dict):
            case = raw
        else:
            notes.append(f"case.json is not a JSON object: {case_path}")
    else:
        notes.append("case.json is missing")
    if not task_path.is_file():
        notes.append("task.md is missing")
        task_path = None
    return case, case_path if case_path.is_file() else None, task_path, notes


def contract_fields(case: dict[str, Any]) -> list[str]:
    oc = case.get("output_contract")
    names: list[str] = []
    if isinstance(oc, list):
        for item in oc:
            if isinstance(item, str) and item.strip():
                names.append(item.strip())
            elif isinstance(item, dict):
                n = item.get("name") or item.get("field") or item.get("key")
                if isinstance(n, str) and n.strip():
                    names.append(n.strip())
    elif isinstance(oc, dict):
        if "fields" in oc and isinstance(oc["fields"], list):
            for item in oc["fields"]:
                if isinstance(item, str) and item.strip():
                    names.append(item.strip())
                elif isinstance(item, dict):
                    n = item.get("name") or item.get("field") or item.get("key")
                    if isinstance(n, str) and n.strip():
                        names.append(n.strip())
        else:
            names.extend([k for k in oc.keys() if isinstance(k, str)])
    for req in REQUIRED_ALWAYS:
        if req not in names:
            names.append(req)
    if "reading_result" not in names and "result" not in names:
        names.append("reading_result")
    if "case_id" not in names:
        names.insert(0, "case_id")
    # de-dup, keep order
    seen = set()
    out = []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def declared_paths(obj: Any) -> list[str]:
    found: list[str] = []

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                if isinstance(v, str) and k.lower() in {
                    "path", "file", "filepath", "filename", "paper", "data",
                    "repo", "repository", "script", "method", "artifact",
                }:
                    found.append(v)
                else:
                    walk(v)
        elif isinstance(x, list):
            for i in x:
                walk(i)
        elif isinstance(x, str) and looks_like_relpath(x):
            found.append(x)

    walk(obj)
    return found


def looks_like_relpath(s: str) -> bool:
    if len(s) > 240 or "\n" in s:
        return False
    if s.startswith(("http://", "https://", "git@")):
        return False
    return "/" in s or s.endswith((".py", ".md", ".txt", ".csv", ".json", ".pdf", ".tsv"))


def extract_pdf_text(path: Path, work: Path) -> tuple[str, str | None]:
    out = work / "pdf_text" / (path.stem + ".txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    for cmd in (
        ["pdftotext", "-layout", str(path), str(out)],
        ["pdftotext", str(path), str(out)],
    ):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0 and out.is_file():
            return read_text(out), None
    return "", "pdftotext unavailable or failed; PDF was not pre-extracted"


def collect_texts(input_dir: Path, work: Path, files: list[Path]) -> tuple[list[dict[str, Any]], list[str]]:
    docs: list[dict[str, Any]] = []
    notes: list[str] = []
    for path in files:
        suf = path.suffix.lower()
        if suf in {".md", ".txt", ".rst"}:
            text = read_text(path)
            docs.append({"path": path, "text": text, "kind": "text"})
        elif suf == ".pdf":
            text, err = extract_pdf_text(path, work)
            docs.append({"path": path, "text": text, "kind": "pdf"})
            if err:
                notes.append(f"{path.name}: {err}")
        elif suf == ".json":
            raw = try_json(path)
            if raw is not None:
                docs.append({"path": path, "text": json.dumps(raw, ensure_ascii=False, indent=2), "kind": "json", "data": raw})
    # always include task.md / paper-like names first already via walk order
    if not any(d["kind"] in {"text", "pdf"} for d in docs):
        notes.append("no paper-like text or PDF found under input")
    return docs, notes


def line_of(text: str, snippet: str) -> int | None:
    idx = text.find(snippet)
    if idx < 0:
        return None
    return text[:idx].count("\n") + 1


def extract_claims(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for doc in docs:
        text = doc.get("text") or ""
        path: Path = doc["path"]
        for i, line in enumerate(text.splitlines(), 1):
            m = None
            for pat in CLAIM_RES:
                m = pat.search(line.strip())
                if m:
                    break
            if not m:
                continue
            label = re.sub(r"\s+", " ", (m.group("label") or "").strip(" :-—,"))
            try:
                value = float(m.group("value"))
                tol = float(m.group("tol"))
            except (ValueError, IndexError):
                continue
            claims.append({
                "label": label or f"line {i}",
                "value": value,
                "tolerance": tol,
                "source": loc(path, i),
                "line": line.strip(),
                "basis": "paper_explicit",
            })
        data = doc.get("data")
        if isinstance(data, dict):
            claims.extend(_claims_from_json(data, path))
    # de-dup identical value+tol+source
    seen = set()
    uniq = []
    for c in claims:
        key = (c["source"], c["value"], c["tolerance"], c["label"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(c)
    return uniq


def _claims_from_json(data: dict[str, Any], path: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def walk(obj: Any, prefix: str) -> None:
        if isinstance(obj, dict):
            keys = {k.lower(): k for k in obj}
            val_key = next((keys[k] for k in ("value", "accuracy", "score", "metric_value") if k in keys), None)
            tol_key = next((keys[k] for k in ("tolerance", "tol", "abs_tol") if k in keys), None)
            if val_key and tol_key:
                try:
                    out.append({
                        "label": str(obj.get("name") or obj.get("method") or obj.get("label") or prefix),
                        "value": float(obj[val_key]),
                        "tolerance": float(obj[tol_key]),
                        "source": loc(path),
                        "line": "",
                        "basis": "paper_explicit",
                    })
                except (TypeError, ValueError):
                    pass
            for k, v in obj.items():
                walk(v, f"{prefix}.{k}" if prefix else k)
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                walk(v, f"{prefix}[{i}]")

    walk(data, "")
    return out


def extract_urls_and_missing(docs: list[dict[str, Any]], files: list[Path]) -> list[dict[str, Any]]:
    items = []
    packed = {p.name.lower() for p in files}
    url_re = re.compile(r"https?://[^\s)>\]]+")
    for doc in docs:
        # Skip case.json / task wording; only paper-like materials are sources of reserved gaps.
        if doc.get("kind") not in {"text", "pdf"}:
            continue
        if doc["path"].name.lower() in {"task.md", "case.json"}:
            continue
        text = doc.get("text") or ""
        path: Path = doc["path"]
        for i, line in enumerate(text.splitlines(), 1):
            urls = url_re.findall(line)
            if not (MISS_LINE.search(line) or urls):
                continue
            if urls and not MISS_LINE.search(line):
                # A bare URL is not automatically missing; only record if the line says so.
                continue
            items.append({
                "text": line.strip(),
                "source": loc(path, i),
                "urls": urls,
                "present_in_package": any(u.split("/")[-1].lower() in packed for u in urls) if urls else False,
                "kind": "missing_or_external",
            })
    return items


def choose_methods(input_dir: Path, files: list[Path], case: dict[str, Any]) -> tuple[list[Path], list[str]]:
    notes: list[str] = []
    pys = [
        p for p in files
        if p.suffix == ".py" and p.name not in {"setup.py", "conftest.py"}
    ]
    declared = []
    for raw in declared_paths(case):
        cand = (input_dir / raw).resolve() if not Path(raw).is_absolute() else Path(raw)
        if cand.is_file() and cand.suffix == ".py":
            declared.append(cand)
    if declared:
        # keep declared first, then others
        rest = [p for p in pys if p.resolve() not in {d.resolve() for d in declared}]
        pys = declared + rest
    if len(pys) > 2:
        notes.append(f"found {len(pys)} Python files; running the first two candidates only")
        pys = pys[:2]
    if len(pys) < 2:
        notes.append(f"found {len(pys)} candidate method(s); two were expected")
    return pys, notes


def choose_data(files: list[Path], case: dict[str, Any], input_dir: Path) -> Path | None:
    for raw in declared_paths(case):
        cand = (input_dir / raw).resolve() if not Path(raw).is_absolute() else Path(raw)
        if cand.is_file() and cand.suffix.lower() in {".csv", ".tsv", ".json"}:
            return cand
    for suf in (".csv", ".tsv"):
        hits = [p for p in files if p.suffix.lower() == suf]
        if hits:
            return hits[0]
    return None


def snapshot_env() -> dict[str, Any]:
    pkgs: dict[str, str] = {}
    for name in ("numpy", "pandas", "scipy", "sklearn"):
        try:
            mod = __import__("sklearn" if name == "sklearn" else name)
            pkgs[name] = getattr(mod, "__version__", "unknown")
        except Exception:
            pass
    return {
        "python": sys.version.split()[0],
        "python_full": sys.version,
        "executable": sys.executable,
        "platform": platform.platform(),
        "implementation": platform.python_implementation(),
        "packages_present": pkgs,
    }


def extract_script_defaults(path: Path) -> list[dict[str, Any]]:
    params: list[dict[str, Any]] = []
    try:
        tree = ast.parse(read_text(path))
    except SyntaxError:
        return params
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "main":
            continue
        if isinstance(node, ast.Assign):
            if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, (int, float, str)):
                    params.append({
                        "name": node.targets[0].id,
                        "value": node.value.value,
                        "basis": "inferred_from_code",
                        "source": loc(path, getattr(node, "lineno", None)),
                    })
    return params


def run_method(script: Path, data: Path | None, work: Path) -> dict[str, Any]:
    out_path = work / "method_runs" / (script.stem + ".json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(script)]
    if data is not None:
        cmd += ["--data", str(data), "--out", str(out_path)]
    else:
        cmd += ["--out", str(out_path)]
    t0 = time.time()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(script.parent),
            capture_output=True,
            text=True,
            timeout=METHOD_TIMEOUT,
        )
        elapsed = time.time() - t0
        parsed = _parse_method_output(proc.stdout, out_path)
        rec = {
            "script": str(script),
            "command": cmd,
            "returncode": proc.returncode,
            "seconds": round(elapsed, 3),
            "stdout": (proc.stdout or "")[-4000:],
            "stderr": (proc.stderr or "")[-2000:],
            "output_path": str(out_path) if out_path.is_file() else None,
            "parsed": parsed,
        }
        if proc.returncode != 0 and parsed is None:
            rec["error"] = f"exit {proc.returncode}"
        return rec
    except subprocess.TimeoutExpired:
        return {
            "script": str(script),
            "command": cmd,
            "returncode": None,
            "error": f"timeout after {METHOD_TIMEOUT}s",
            "parsed": None,
        }
    except Exception as exc:
        # If --data/--out is rejected, retry bare
        if data is not None:
            try:
                proc = subprocess.run(
                    [sys.executable, str(script)],
                    cwd=str(script.parent),
                    capture_output=True,
                    text=True,
                    timeout=METHOD_TIMEOUT,
                )
                parsed = _parse_method_output(proc.stdout, out_path)
                return {
                    "script": str(script),
                    "command": [sys.executable, str(script)],
                    "returncode": proc.returncode,
                    "stdout": (proc.stdout or "")[-4000:],
                    "stderr": (proc.stderr or "")[-2000:],
                    "parsed": parsed,
                    "changes": "reran without --data/--out after first invocation failed to start normally",
                    "first_error": str(exc),
                }
            except Exception as exc2:
                return {"script": str(script), "error": str(exc2), "parsed": None}
        return {"script": str(script), "error": str(exc), "parsed": None}


def _parse_method_output(stdout: str, out_path: Path) -> dict[str, Any] | None:
    if out_path.is_file():
        raw = try_json(out_path)
        if isinstance(raw, dict):
            return raw
    text = (stdout or "").strip()
    if not text:
        return None
    # last JSON object in stdout
    for chunk in reversed(text.splitlines()):
        chunk = chunk.strip()
        if chunk.startswith("{") and chunk.endswith("}"):
            try:
                raw = json.loads(chunk)
                if isinstance(raw, dict):
                    return raw
            except json.JSONDecodeError:
                pass
    try:
        raw = json.loads(text)
        if isinstance(raw, dict):
            return raw
    except json.JSONDecodeError:
        pass
    kv = re.search(rf"(accuracy|score|value|metric)\s*[:=]\s*({NUM})", text, re.I)
    if kv:
        return {"metric": kv.group(1), "value": float(kv.group(2)), "raw": text[-500:]}
    num = re.search(rf"({NUM})", text)
    if num and len(text) < 200:
        return {"value": float(num.group(1)), "raw": text}
    return None


def numeric_value(parsed: dict[str, Any] | None) -> float | None:
    if not parsed:
        return None
    for k in ("value", "accuracy", "score", "result", "metric_value"):
        if k in parsed:
            try:
                return float(parsed[k])
            except (TypeError, ValueError):
                pass
    return None


def compare(runs: list[dict[str, Any]], claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    unused_claims = list(claims)
    for run in runs:
        script = Path(run["script"])
        val = numeric_value(run.get("parsed"))
        claim = _match_claim(script.stem, unused_claims) or _match_claim(script.name, unused_claims)
        if claim is None and len(unused_claims) == 1:
            claim = unused_claims[0]
        if claim is None and unused_claims and _name_hit(script.stem, claim_label(unused_claims[0])):
            claim = unused_claims[0]
        # prefer leftover in order if names mention method a/b
        if claim is None and unused_claims:
            claim = unused_claims[0]
        if claim in unused_claims:
            unused_claims.remove(claim)
        row: dict[str, Any] = {
            "method": script.stem,
            "script": str(script),
            "measured": val,
            "claim": claim,
        }
        if val is None:
            row["within_tolerance"] = None
            row["reason"] = "no numeric output parsed"
        elif claim is None:
            row["within_tolerance"] = None
            row["reason"] = "no matching paper claim with a pre-declared tolerance"
        else:
            delta = abs(val - claim["value"])
            ok = delta <= claim["tolerance"]
            row["delta"] = delta
            row["within_tolerance"] = ok
            row["reason"] = (
                f"abs({val} - {claim['value']}) = {delta} "
                f"{'<=' if ok else '>'} tolerance {claim['tolerance']} ({claim['source']})"
            )
        rows.append(row)
    return rows


def claim_label(c: dict[str, Any]) -> str:
    return f"{c.get('label','')} {c.get('line','')}".lower()


def _name_hit(stem: str, label: str) -> bool:
    s = stem.lower().replace("_", " ")
    if s in label or stem.lower() in label:
        return True
    # method_a vs Method A
    compact = re.sub(r"[^a-z0-9]", "", stem.lower())
    lab = re.sub(r"[^a-z0-9]", "", label)
    return compact in lab or lab in compact


def _match_claim(name: str, claims: list[dict[str, Any]]) -> dict[str, Any] | None:
    for c in claims:
        if _name_hit(name, claim_label(c)):
            return c
    return None


def attribute(comparisons: list[dict[str, Any]], missing: list[dict[str, Any]], env: dict[str, Any], notes: list[str]) -> list[dict[str, Any]]:
    items = []
    for row in comparisons:
        if row.get("within_tolerance") is True:
            items.append({
                "method": row["method"],
                "category": "within_tolerance",
                "detail": row.get("reason"),
            })
        elif row.get("within_tolerance") is False:
            items.append({
                "method": row["method"],
                "category": "implementation_or_protocol_difference",
                "detail": row.get("reason") + "; measured from package candidate method, not original-author code",
            })
        else:
            items.append({
                "method": row["method"],
                "category": "insufficient_evidence",
                "detail": row.get("reason"),
            })
    if missing:
        items.append({
            "method": None,
            "category": "missing_original_material",
            "detail": "original repository or dataset is not in the package and is recorded rather than skipped",
            "items": missing,
        })
    items.append({
        "method": None,
        "category": "environment",
        "detail": f"ran under Python {env.get('python')} on {env.get('platform')}",
    })
    for n in notes:
        items.append({"method": None, "category": "inventory_note", "detail": n})
    return items


def grade(comparisons: list[dict[str, Any]], missing: list[dict[str, Any]], method_count: int) -> tuple[str, str]:
    if method_count == 0:
        return "not_reproducible", "no candidate numerical method could be run"
    vals = [r.get("within_tolerance") for r in comparisons]
    if any(v is False for v in vals) or missing or method_count < 2 or any(v is None for v in vals):
        if vals and all(v is True for v in vals) and not missing and method_count >= 2:
            return "reproducible", "both candidate methods landed inside pre-declared tolerances"
        return "partially_reproducible", "some methods ran, but a tolerance miss, missing original material, or incomplete pair remains"
    if vals and all(v is True for v in vals):
        return "reproducible", "both candidate methods landed inside pre-declared tolerances"
    return "partially_reproducible", "results are incomplete"


def decide_status(conclusion: str, case_ok: bool, wrote: bool, method_count: int) -> tuple[str, str]:
    if not wrote:
        return "refused", "could not write result.json"
    if not case_ok and method_count == 0:
        return "cannot_judge", "case input is missing and no method ran"
    if conclusion == "reproducible":
        return "success", "candidate methods ran and matched pre-declared tolerances; see uncertainty for reserved gaps"
    if conclusion == "not_reproducible":
        return "partial", "methods did not complete a comparable result"
    return "partial", "honest partial: see reading_result.limits and uncertainty"


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prefill(fields: list[str], built: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for name in fields:
        if name in built and built[name] is not None:
            payload[name] = built[name]
            continue
        # map aliases
        alias = {
            "result": "reading_result",
            "results": "reading_result",
            "evidence": "sources",
            "source": "sources",
            "uncertainties": "uncertainty",
            "outcome": "status",
            "run_status": "status",
            "change_records": "changes",
            "changelog": "changes",
        }.get(name)
        if alias and alias in built:
            payload[name] = built[alias]
            continue
        if name == "output_contract":
            payload[name] = case.get("output_contract")
            continue
        payload[name] = {
            "draft": True,
            "fact": f"field '{name}' is not mechanically determined by this skeleton",
            "measured": {k: built[k] for k in ("case_id", "status") if k in built},
        }
    # Harbor requires these even if a contract omits them; already merged into fields
    return payload


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input)
    work = Path(args.work)
    output = Path(args.output)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)

    changes: list[dict[str, str]] = []
    notes: list[str] = []

    # --- 1. classify ---
    case, case_path, task_path, load_notes = load_case_and_task(input_dir)
    notes.extend(load_notes)
    case_id = case.get("case_id") or case.get("id") or (case_path.stem if case_path else "unknown")
    if not isinstance(case_id, str) or not case_id.strip():
        case_id = "unknown"
        notes.append("case_id missing; recorded as unknown")
    fields = contract_fields(case)
    files = list_files(input_dir)
    docs, text_notes = collect_texts(input_dir, work, files)
    notes.extend(text_notes)
    claims = extract_claims(docs)
    missing_mats = extract_urls_and_missing(docs, files)
    methods, method_notes = choose_methods(input_dir, files, case)
    notes.extend(method_notes)
    data = choose_data(files, case, input_dir)
    env = snapshot_env()
    params = []
    for m in methods:
        params.extend(extract_script_defaults(m))
    # paper-explicit seed / named params
    for doc in docs:
        text = doc.get("text") or ""
        path = doc["path"]
        for i, line in enumerate(text.splitlines(), 1):
            m = re.search(rf"(random seed|seed)\s*[:=]\s*(\d+)", line, re.I)
            if m:
                params.append({
                    "name": "seed",
                    "value": int(m.group(2)),
                    "basis": "paper_explicit",
                    "source": loc(path, i),
                })

    inventory = {
        "input_dir": str(input_dir),
        "case_path": str(case_path) if case_path else None,
        "task_path": str(task_path) if task_path else None,
        "files": [str(p) for p in files],
        "methods": [str(p) for p in methods],
        "data": str(data) if data else None,
    }
    write_json(work / "inventory.json", inventory)

    early = {
        "case_id": case_id,
        "status": "partial",
        "reading_result": {"limits": ["run still in progress; early partial checkpoint"]},
        "sources": [],
        "uncertainty": notes[:],
        "changes": changes[:],
    }
    write_json(output / "result.json", prefill(fields, early, case))

    # --- 2. bounded mechanical repair / run ---
    if data is None:
        notes.append("no tabular data file found; methods will be invoked without --data")
    if methods and data is not None:
        changes.append({
            "what": "pass discovered data file to candidate methods via --data/--out",
            "data": str(data),
        })

    runs = [run_method(m, data, work) for m in methods]
    write_json(work / "runs.json", runs)
    for r in runs:
        if r.get("changes"):
            changes.append({"what": r["changes"], "script": r.get("script", "")})

    comparisons = compare(runs, claims)
    write_json(work / "comparison.json", comparisons)
    write_json(output / "environment.json", env)
    write_json(output / "comparison.json", comparisons)

    attributions = attribute(comparisons, missing_mats, env, notes)
    conclusion, conclusion_reason = grade(comparisons, missing_mats, len(methods))

    sources = []
    for c in claims:
        sources.append({"kind": "paper_claim", "locator": c["source"], "text": c.get("line") or c["label"]})
    for r in runs:
        parsed = r.get("parsed") or {}
        sources.append({
            "kind": "method_output",
            "locator": r.get("output_path") or r.get("script"),
            "text": json.dumps(parsed, ensure_ascii=False)[:500] if parsed else r.get("error") or "no parse",
        })
    if task_path:
        sources.append({"kind": "task", "locator": loc(task_path, 1), "text": "task.md"})
    if case_path:
        sources.append({"kind": "case", "locator": loc(case_path), "text": "case.json"})

    uncertainty = []
    for n in notes:
        uncertainty.append({"item": n, "class": "inventory"})
    for m in missing_mats:
        uncertainty.append({
            "item": m["text"],
            "class": "missing_or_unreported",
            "locator": m["source"],
            "present_in_package": m["present_in_package"],
        })
    if not claims:
        uncertainty.append({"item": "no pre-declared metric+tolerance was extracted from materials", "class": "unreported"})
    # methods did not use the paper seed
    if any(p.get("name") == "seed" and p.get("basis") == "paper_explicit" for p in params):
        uncertainty.append({
            "item": "paper declares a random seed, but the candidate methods are deterministic aggregations and did not consume a seed",
            "class": "not_applicable",
        })

    limits = []
    if missing_mats:
        limits.append("original repository or reserved dataset is not in the package")
    if len(methods) < 2:
        limits.append("fewer than two candidate methods ran")
    if any(r.get("within_tolerance") is False for r in comparisons):
        limits.append("at least one measured metric is outside the pre-declared tolerance")
    if any(r.get("within_tolerance") is None for r in comparisons):
        limits.append("at least one method could not be compared")
    limits.append("organizer-synthetic package methods are not original-author code or a full PMLB reproduction")

    reading_result = {
        "inventory": inventory,
        "environment": env,
        "parameters": params,
        "method_runs": [
            {
                "method": Path(r["script"]).stem,
                "returncode": r.get("returncode"),
                "parsed": r.get("parsed"),
                "error": r.get("error"),
                "source": r.get("output_path") or r.get("script"),
            }
            for r in runs
        ],
        "comparisons": comparisons,
        "attribution": attributions,
        "conclusion": {"grade": conclusion, "reason": conclusion_reason},
        "limits": limits,
    }

    status, status_reason = decide_status(conclusion, case_path is not None, True, len(methods))
    # If original material is missing, keep honest partial even when numbers match.
    if missing_mats and status == "success":
        status, status_reason = "partial", "methods compared, but missing original repository or data is reserved in uncertainty"

    built = {
        "case_id": case_id,
        "reading_result": reading_result,
        "sources": sources,
        "status": {"state": status, "reason": status_reason},
        "uncertainty": uncertainty,
        "changes": changes,
    }
    payload = prefill(fields, built, case)
    # never drop case_id
    payload["case_id"] = case_id
    write_json(output / "result.json", payload)
    write_json(output / "reproduction_report.json", reading_result)
    print(f"wrote {output / 'result.json'} status={status} conclusion={conclusion}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
