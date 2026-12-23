#!/usr/bin/env python3
"""End-to-end regression checks for declared-plan selection recovery."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from feasibility_audit import resolve_selection

HERE = Path(__file__).resolve().parent
MODULE = HERE.parent
AUDIT_SCRIPT = HERE / "feasibility_audit.py"
PROJECTION_SCRIPT = HERE / "contract_projection.py"
EXAMPLE_INPUT = MODULE / "examples" / "synthetic" / "input"
EXAMPLE_AUDIT = MODULE / "examples" / "synthetic" / "feasibility_audit.normalized.json"


def run_audit(audit, work, output):
    return subprocess.run(
        [sys.executable, str(AUDIT_SCRIPT), "run", "--input", str(EXAMPLE_INPUT),
         "--work", str(work), "--output", str(output), "--audit", str(audit)],
        check=False, capture_output=True, text=True,
    )


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def assert_projection(case, output, expected=0):
    proc = subprocess.run(
        [sys.executable, str(PROJECTION_SCRIPT), "--case", str(case),
         "--result", str(output / "result.json"),
         "--certificate", str(output / "feasibility_certificate.json")],
        check=False, capture_output=True, text=True,
    )
    assert proc.returncode == expected, (proc.returncode, proc.stdout, proc.stderr)


def main():
    ordered = {"plans": [{"id": "v1"}, {"id": "v2"}, {"id": "v3"}]}
    multi = resolve_selection("v1", ordered, [
        {"plan_id": "v1", "state": "infeasible"},
        {"plan_id": "v2", "state": "feasible"},
        {"plan_id": "v3", "state": "feasible"},
    ])
    assert multi["selected_plan"] == "v3"
    assert multi["selection_basis"] == "latest_feasible_declared_version_after_request_rejection"
    older = resolve_selection("v1", ordered, [
        {"plan_id": "v1", "state": "infeasible"},
        {"plan_id": "v2", "state": "feasible"},
        {"plan_id": "v3", "state": "infeasible"},
    ])
    assert older["selected_plan"] == "v2"
    assert older["selection_basis"] == "sole_feasible_declared_plan"

    source_audit = load(EXAMPLE_AUDIT)
    with tempfile.TemporaryDirectory(prefix="selection-recovery-") as tmp:
        root = Path(tmp)

        baseline_audit = root / "baseline.json"
        baseline_audit.write_text(json.dumps(source_audit), encoding="utf-8")
        baseline_out = root / "baseline-out"
        baseline = run_audit(baseline_audit, root / "baseline-work", baseline_out)
        assert baseline.returncode == 0, baseline.stderr
        baseline_result = load(baseline_out / "result.json")
        baseline_certificate = load(baseline_out / "feasibility_certificate.json")
        assert baseline_result["selected_plan"] == "v3"
        assert baseline_result["requested_selection_disposition"] == "accepted"
        assert baseline_result["selection_basis"] == "requested_plan_is_feasible"
        assert baseline_result["feasibility_summary"]["fallback_applied"] is False
        assert_projection(EXAMPLE_INPUT / "case.json", baseline_out)
        repeat_out = root / "repeat-out"
        repeat = run_audit(baseline_audit, root / "repeat-work", repeat_out)
        assert repeat.returncode == 0, repeat.stderr
        for name in ("result.json", "feasibility_certificate.json", "parameter_audit.csv",
                     "constraint_report.md", "validation.json", "run_manifest.json"):
            assert (baseline_out / name).read_bytes() == (repeat_out / name).read_bytes(), name

        rejected_audit = deepcopy(source_audit)
        rejected_audit["selected_plan"] = "v1"
        rejected_path = root / "rejected.json"
        rejected_path.write_text(json.dumps(rejected_audit), encoding="utf-8")
        rejected_out = root / "rejected-out"
        rejected = run_audit(rejected_path, root / "rejected-work", rejected_out)
        assert rejected.returncode == 0, rejected.stderr
        rejected_result = load(rejected_out / "result.json")
        rejected_certificate = load(rejected_out / "feasibility_certificate.json")
        rejected_validation = load(rejected_out / "validation.json")
        assert rejected_result["status"] == "complete"
        assert rejected_result["requested_selected_plan"] == "v1"
        assert rejected_result["requested_selection_disposition"] == "rejected_infeasible"
        assert rejected_result["selected_plan"] == "v3"
        assert rejected_result["feasibility_summary"]["fallback_applied"] is True
        assert rejected_result["selection_basis"] == "sole_feasible_declared_plan"
        assert rejected_validation["valid"] is True
        assert [w["code"] for w in rejected_validation["warnings"]] == ["feasible_alternative_selected"]
        assert rejected_certificate["plan_evaluations"] == baseline_certificate["plan_evaluations"]
        assert rejected_result["response_metrics"] == baseline_result["response_metrics"]
        assert rejected_result["controls"] == baseline_result["controls"]
        assert rejected_result["resources"] == baseline_result["resources"]
        assert_projection(EXAMPLE_INPUT / "case.json", rejected_out)

        tampered = load(rejected_out / "result.json")
        review = tampered["optimization_summary"]["certified_candidate_review"]
        review["requested_selection_disposition"] = "accepted"
        (rejected_out / "result.json").write_text(json.dumps(tampered), encoding="utf-8")
        assert_projection(EXAMPLE_INPUT / "case.json", rejected_out, expected=2)

        null_audit = deepcopy(source_audit)
        null_audit["selected_plan"] = None
        null_path = root / "null.json"
        null_path.write_text(json.dumps(null_audit), encoding="utf-8")
        null_out = root / "null-out"
        null_selected = run_audit(null_path, root / "null-work", null_out)
        assert null_selected.returncode == 0, null_selected.stderr
        null_result = load(null_out / "result.json")
        assert null_result["selected_plan"] == "v3"
        assert null_result["requested_selection_disposition"] == "not_requested"
        assert null_result["selection_basis"] == "sole_feasible_declared_plan"

        unknown_audit = deepcopy(source_audit)
        unknown_audit["selected_plan"] = "v3"
        for plan in unknown_audit["plans"]:
            plan["unknowns"] = ["Prospective booking clause has not been independently resolved; no execution is authorized."]
        unknown_path = root / "unknown.json"
        unknown_path.write_text(json.dumps(unknown_audit), encoding="utf-8")
        unknown_out = root / "unknown-out"
        unknown = run_audit(unknown_path, root / "unknown-work", unknown_out)
        assert unknown.returncode == 0, unknown.stderr
        unknown_result = load(unknown_out / "result.json")
        unknown_validation = load(unknown_out / "validation.json")
        assert unknown_result["status"] == "complete"
        assert unknown_result["selected_plan"] is None
        assert unknown_result["requested_selection_disposition"] == "rejected_unknown"
        assert unknown_result["feasibility_summary"]["no_feasible_declared_candidate"] is True
        assert unknown_validation["valid"] is True
        assert [w["code"] for w in unknown_validation["warnings"]] == [
            "requested_selection_rejected_no_feasible_alternative"
        ]

    print("selection_recovery_selftest=PASS")
    print("baseline=accepted_v3; rejected_request=complete_fallback_v3; null_request=complete_fallback_v3; latest_feasible=v3")
    print("all_unknown=complete_null; arithmetic_and_nonselection_fields=preserved; clean_rerun=byte_identical; projection_tamper=rejected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
