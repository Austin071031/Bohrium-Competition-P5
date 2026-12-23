#!/usr/bin/env python3
"""Publish two isolated module reviews without upgrading a failed gate."""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path


def load(path):
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def copy_module(source, destination):
    if not source.is_dir():
        raise ValueError(f"module output directory missing: {source}")
    shutil.copytree(source, destination, dirs_exist_ok=True)


def publish(args):
    case = load(args.case)
    case_id = case.get("case_id")
    feasibility_dir = Path(args.feasibility_dir)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    result = load(feasibility_dir / "result.json")
    feasibility_validation = load(feasibility_dir / "validation.json")
    if result.get("case_id") != case_id:
        raise ValueError("feasibility result case_id does not match case.json")
    feasibility_ok = result.get("status") == "complete" and feasibility_validation.get("valid") is True
    copy_module(feasibility_dir, output / "feasibility")

    sequential = {"status": args.sequential_state, "reason": args.reason}
    sequential_ok = args.sequential_state == "not_applicable"
    if args.sequential_state == "not_applicable" and not str(args.reason or "").strip():
        raise ValueError("not_applicable sequential state requires a specific reason")
    if args.sequential_state == "applicable":
        sequential_dir = Path(args.sequential_dir)
        sequential_result = load(sequential_dir / "result.json")
        sequential_validation = load(sequential_dir / "validation.json")
        if sequential_result.get("case_id") != case_id:
            raise ValueError("sequential result case_id does not match case.json")
        sequential_ok = sequential_result.get("status") == "complete" and sequential_validation.get("valid") is True
        copy_module(sequential_dir, output / "sequential")
        batch = load(sequential_dir / "next_batch.json")
        if batch.get("case_id") != case_id:
            raise ValueError("sequential next_batch case_id does not match case.json")
        sequential = {
            "status": sequential_result.get("status"),
            "valid": sequential_validation.get("valid"),
            "next_batch": batch.get("next_batch", []),
            "stop_decision": batch.get("stop_decision"),
            "budget": batch.get("budget"),
            "artifacts": "sequential/",
            "prediction_caveat": "Candidate responses are predictions requiring measurement; nearest distance is not statistical uncertainty.",
        }
        if not sequential_ok:
            sequential["errors"] = sequential_validation.get("errors", [])
    result["sequential_search"] = sequential
    result.setdefault("change_records", []).append({"stage": "duo_publish", "action": "Attached isolated module dispositions without changing original contract keys."})
    if isinstance(result.get("sources"), dict):
        result["sources"]["module_artifacts"] = {"feasibility": "feasibility/", "sequential": "sequential/" if args.sequential_state == "applicable" else None}
    elif isinstance(result.get("sources"), list):
        result["sources"].append({"module_artifacts": ["feasibility/"] + (["sequential/"] if args.sequential_state == "applicable" else [])})
    if feasibility_ok and sequential_ok:
        result["status"] = "complete"
    elif result.get("status") == "complete":
        result["status"] = "cannot_judge"
        result.setdefault("uncertainty", []).append("An applicable sequential module failed validation; see sequential_search.errors.")
    valid = result.get("status") == "complete"
    dump(output / "result.json", result)
    validation = {
        "case_id": case_id,
        "valid": valid,
        "status": result.get("status"),
        "feasibility_valid": feasibility_ok,
        "sequential_state": args.sequential_state,
        "sequential_valid_or_not_applicable": sequential_ok,
        "original_contract_fields_preserved": True,
        "synthetic": bool(case.get("synthetic", False)),
    }
    dump(output / "validation.json", validation)
    selected = result.get("selected_plan")
    lines = [
        "# Dual-module constrained optimization report", "",
        "**SYNTHETIC EXAMPLE — not a formal case result.**" if case.get("synthetic") else "Actual input case; no prediction is an observation or approval.",
        "", f"- case_id: `{case_id}`", f"- status: `{result['status']}`",
        f"- certified fixed-candidate selection: `{selected}`",
        f"- requested selection disposition: `{result.get('requested_selection_disposition')}`",
        f"- selection basis: `{result.get('selection_basis')}`; fallback applied: `{result.get('feasibility_summary', {}).get('fallback_applied')}`",
        f"- feasibility review: `{result['status'] if not feasibility_ok else 'complete'}`; details in `feasibility/`",
        f"- sequential review: `{sequential['status']}`; " + (str(sequential.get("reason")) if args.sequential_state == "not_applicable" else "details in `sequential/`"),
        "", "No failed module is upgraded by publication. Real execution still requires the source-specified responsible expert confirmation.", "",
    ]
    (output / "duo_report.md").write_text("\n".join(lines), encoding="utf-8")
    artifacts = []
    for path in sorted(p for p in output.rglob("*") if p.is_file() and p.name != "run_manifest.json"):
        artifacts.append({"path": path.relative_to(output).as_posix(), "sha256": digest(path), "size_bytes": path.stat().st_size})
    dump(output / "run_manifest.json", {
        "case_id": case_id, "synthetic": bool(case.get("synthetic", False)),
        "entrypoint": "SKILL.md", "dependencies": ["Python 3 standard library"],
        "case_sha256": digest(args.case), "artifacts": artifacts,
    })
    print(json.dumps(validation, ensure_ascii=False))
    return 0 if valid else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    parser.add_argument("--feasibility-dir", required=True)
    parser.add_argument("--sequential-dir")
    parser.add_argument("--sequential-state", choices=["applicable", "not_applicable"], required=True)
    parser.add_argument("--reason")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.sequential_state == "applicable" and not args.sequential_dir:
        parser.error("applicable sequential state requires --sequential-dir")
    try:
        return publish(args)
    except Exception as exc:
        output = Path(args.output)
        output.mkdir(parents=True, exist_ok=True)
        partial_path = output / "result.json"
        if partial_path.is_file():
            try:
                partial = load(partial_path)
                partial["status"] = "execution_failure"
                partial.setdefault("uncertainty", []).append(f"Duo publication failed: {type(exc).__name__}: {exc}")
                dump(partial_path, partial)
            except Exception:
                pass
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
