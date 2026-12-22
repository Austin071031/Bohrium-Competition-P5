#!/usr/bin/env python3
"""Regression tests for source binding, paired checks, coverage, and profiling."""
from __future__ import annotations

import copy
import csv
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

import provenance_audit as audit
import source_profile


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "synthetic"
BASE_ANALYSIS = json.loads((EXAMPLE / "analysis.json").read_text(encoding="utf-8"))


def run_mutation(name: str, mutate, expected_exit: int, required_error: str | None = None) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"provenance-{name}-") as temporary:
        root = Path(temporary)
        input_dir = root / "input"
        shutil.copytree(EXAMPLE / "input", input_dir)
        analysis = copy.deepcopy(BASE_ANALYSIS)
        mutate(analysis, input_dir)
        analysis_path = root / "analysis.json"
        audit.dump_json(analysis_path, analysis)
        output = root / "output"
        work = root / "work"
        exit_code = audit.audit_analysis(input_dir, input_dir / "case.json", analysis_path, work, output)
        result = json.loads((output / "result.json").read_text(encoding="utf-8"))
        errors = result.get("errors", [])
        assert exit_code == expected_exit, f"{name}: exit {exit_code}, errors={errors}"
        if required_error is not None:
            assert any(required_error in item for item in errors), f"{name}: missing {required_error!r}; errors={errors}"
        return {"name": name, "exit": exit_code, "errors": len(errors)}


def no_change(analysis: dict, input_dir: Path) -> None:
    return None


def test_audit_rules() -> list[dict]:
    outcomes = []
    outcomes.append(run_mutation("positive", no_change, 0))

    def value_mismatch(analysis, _):
        analysis["observations"][-1]["value"] = 25.0
    outcomes.append(run_mutation("value-mismatch", value_mismatch, 2, "does not match any numeric source anchor"))

    def nonmeasured_baseline(analysis, _):
        analysis["observations"][4]["status"] = "above_range"
    outcomes.append(run_mutation("nonmeasured-baseline", nonmeasured_baseline, 2))

    def duplicate_baseline(analysis, _):
        analysis["baselines"][0]["observation_ids"].append("T1_60")
    outcomes.append(run_mutation("duplicate-baseline", duplicate_baseline, 2, "must be unique"))

    def nonmeasured_trend(analysis, _):
        analysis["observations"][4]["status"] = "saturated"
    outcomes.append(run_mutation("nonmeasured-trend", nonmeasured_trend, 2, "must be measured and numeric"))

    def paired_valid(analysis, _):
        analysis["deliverable"]["trends"].append({"id": "paired_demo", "kind": "paired_comparison", "deltas": [2.0], "statement": "Synthetic paired difference."})
        analysis["paired_checks"] = [{"pair_id": "p1", "claim_id": "paired_demo", "left_observation_id": "C1_60", "right_observation_id": "C1_0", "expected_delta": 2.0}]
    outcomes.append(run_mutation("paired-valid", paired_valid, 0))

    def paired_invalid(analysis, _):
        paired_valid(analysis, _)
        analysis["paired_checks"][0]["expected_delta"] = 3.0
    outcomes.append(run_mutation("paired-invalid", paired_invalid, 2, "expected_delta disagrees"))

    def paired_cross_entity(analysis, _):
        analysis["deliverable"]["trends"].append({"id": "paired_bad", "kind": "paired_comparison", "deltas": [-4.0], "statement": "Invalid cross-entity pair."})
        analysis["paired_checks"] = [{"pair_id": "bad_pair", "claim_id": "paired_bad", "left_observation_id": "C1_0", "right_observation_id": "T1_60", "expected_delta": -4.0}]
    outcomes.append(run_mutation("paired-cross-entity", paired_cross_entity, 2, "must share entity"))

    def cross_link(analysis, _):
        analysis["verification_steps"][0]["cause_ids"] = []
    outcomes.append(run_mutation("cross-link", cross_link, 2))

    def deliverable_mismatch(analysis, _):
        analysis["deliverable"]["cause_candidates"] = [{"id": "UNAUDITED", "rank": 1, "status": "supported", "causal_scope": "established"}]
    outcomes.append(run_mutation("deliverable-mismatch", deliverable_mismatch, 2, "consistent projection"))

    def coverage_mismatch(analysis, _):
        analysis["coverage"][0]["expected"] = 13
    outcomes.append(run_mutation("coverage-mismatch", coverage_mismatch, 2, "expected 13 but accounted 12"))

    def valid_none(analysis, _):
        analysis["anomaly_rules"][0]["threshold"] = 1000000.0
        analysis["deliverable"]["anomalies"] = [{"id": "NONE", "status": "none_detected", "method": "Declared synthetic screening rules were applied to all covered observations.", "scope": "12 synthetic readings; no threshold-crossing anomaly."}]
    outcomes.append(run_mutation("none-detected-valid", valid_none, 0))

    def invalid_none(analysis, _):
        analysis["deliverable"]["anomalies"] = [{"id": "NONE", "status": "none_detected", "method": "Declared rule", "scope": "All observations"}]
    outcomes.append(run_mutation("none-detected-invalid", invalid_none, 2, "none_detected must be the sole"))

    def indeterminate_none(analysis, _):
        valid_none(analysis, _)
        analysis["anomaly_rules"][0]["min_n"] = 99
    outcomes.append(run_mutation("none-detected-indeterminate", indeterminate_none, 2, "indeterminate"))

    def unread_input(analysis, input_dir):
        (input_dir / "unread.csv").write_bytes(b"\xff\xfe")
    outcomes.append(run_mutation("unreadable-input", unread_input, 2, "unreadable or failed inputs"))

    def zero_mad(analysis, input_dir):
        measurements = input_dir / "measurements.csv"
        with measurements.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.reader(handle))
        for row_index, observation_index in [(8, 7), (10, 9)]:
            rows[row_index][4] = "14.0"
            analysis["observations"][observation_index]["value"] = 14.0
            analysis["observations"][observation_index]["evidence"][0]["expected"] = 14.0
        with measurements.open("w", encoding="utf-8", newline="") as handle:
            csv.writer(handle, lineterminator="\n").writerows(rows)
        analysis["anomaly_rules"][0]["observation_ids"] = ["T4_60"]
        analysis["anomaly_rules"][0]["zero_mad_absolute_threshold"] = 5.0
        claim = analysis["deliverable"]["anomalies"][0]
        claim.pop("robust_z")
        claim["threshold"] = 5.0
    outcomes.append(run_mutation("zero-mad-valid", zero_mad, 0))

    def zero_mad_wrong_threshold(analysis, input_dir):
        zero_mad(analysis, input_dir)
        analysis["deliverable"]["anomalies"][0]["threshold"] = 3.5
    outcomes.append(run_mutation("zero-mad-wrong-threshold", zero_mad_wrong_threshold, 2, "threshold disagrees"))
    return outcomes


def make_xlsx(path: Path) -> None:
    workbook = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Raw" sheetId="1" r:id="rId1"/></sheets></workbook>"""
    relationships = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>"""
    sheet = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>metric</t></is></c><c r="B1" t="inlineStr"><is><t>value</t></is></c></row><row r="2"><c r="A2" t="inlineStr"><is><t>raw</t></is></c><c r="B2"><v>12.5</v></c></row><row r="3"><c r="A3" t="inlineStr"><is><t>double</t></is></c><c r="B3"><f>B2*2</f><v>25</v></c></row></sheetData></worksheet>"""
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>"""
    root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>"""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", relationships)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)


def test_profiles() -> list[dict]:
    outcomes = []
    with tempfile.TemporaryDirectory(prefix="profile-trace-") as temporary:
        root = Path(temporary)
        profile = source_profile.build_profile(EXAMPLE / "input", root / "work", root / "output", 12, 8)
        assert profile["coverage"]["delimited_parsed"] == 1
        assert profile["trace_feature_rows"] >= 1
        features = (root / "output" / "trace_features.csv").read_text(encoding="utf-8")
        assert "largest_abs_adjacent_delta_y" in features and "csv_cell" in features
        outcomes.append({"name": "trace-profile", "trace_rows": profile["trace_feature_rows"]})
    with tempfile.TemporaryDirectory(prefix="profile-xlsx-") as temporary:
        root = Path(temporary)
        input_dir = root / "input"
        input_dir.mkdir()
        make_xlsx(input_dir / "book.xlsx")
        (input_dir / "case.json").write_text(json.dumps({"case_id": "xlsx-synthetic", "output_contract": {"trends": "test"}}), encoding="utf-8")
        profile = source_profile.build_profile(input_dir, root / "work", root / "output", 12, 8)
        assert profile["coverage"]["worksheets_parsed"] == 1
        sheet = profile["workbooks"][0]["sheets"][0]
        assert sheet["cached_nonempty_cells"] == 6
        assert sheet["formula_cells"] == 1
        export = root / "work" / sheet["full_export"]
        text = export.read_text(encoding="utf-8")
        assert '"formula": "B2*2"' in text and '"cached_value": 25.0' in text
        anchor = {"kind": "xlsx_cell", "path": "book.xlsx", "sheet": "Raw", "cell": "B3", "expected": 25.0}
        inventory = audit.inventory_inputs(input_dir)
        checked = audit.check_anchor(anchor, input_dir, {item["path"]: item for item in inventory["files"]}, "xlsx")
        assert checked["status"] == "pass", checked
        outcomes.append({"name": "xlsx-profile", "cached_cells": sheet["cached_nonempty_cells"], "formula_cells": sheet["formula_cells"]})
    with tempfile.TemporaryDirectory(prefix="profile-197-traces-") as temporary:
        root = Path(temporary)
        input_dir = root / "input"
        input_dir.mkdir()
        for index in range(197):
            lines = ["time_s,force_N,sample_id"]
            lines.extend(f"{time},{index + time * 0.5},S{index:03d}" for time in range(6))
            (input_dir / f"trace_{index:03d}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        profile = source_profile.build_profile(input_dir, root / "work", root / "output", 2, 2)
        assert profile["coverage"]["delimited_parsed"] == 197
        assert profile["trace_feature_rows"] == 197
        assert profile["coverage"]["failed"] == 0
        outcomes.append({"name": "trace-profile-197", "parsed": 197, "feature_rows": profile["trace_feature_rows"]})
    with tempfile.TemporaryDirectory(prefix="work-text-anchor-") as temporary:
        root = Path(temporary)
        input_dir = root / "input"
        input_dir.mkdir()
        (input_dir / "paper.pdf").write_bytes(b"%PDF-synthetic-placeholder")
        work = root / "work"
        work.mkdir()
        (work / "paper.txt").write_text("header\nsource line 2\n", encoding="utf-8")
        inventory = audit.inventory_inputs(input_dir)
        inventory_map = {item["path"]: item for item in inventory["files"]}
        anchor = {"kind": "work_text_line", "path": "paper.pdf", "extracted_path": "paper.txt", "line": 2, "expected": "source line 2"}
        checked = audit.check_anchor(anchor, input_dir, inventory_map, "pdf-text", work)
        assert checked["status"] == "pass", checked
        anchor["extracted_path"] = "../outside.txt"
        escaped = audit.check_anchor(anchor, input_dir, inventory_map, "pdf-text-escape", work)
        assert escaped["status"] == "fail"
        outcomes.append({"name": "work-text-anchor", "valid": "pass", "escape": "rejected"})
    with tempfile.TemporaryDirectory(prefix="csv-reader-") as temporary:
        root = Path(temporary)
        path = root / "table.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            csv.writer(handle, lineterminator="\n").writerows([["note", "value"], ["hello\nworld", "1"]])
        _, rows = audit.read_delimited(path)
        assert rows[1][0] == "hello\nworld"
        path.write_text("note,value\nchanged,9\n", encoding="utf-8")
        audit.inventory_inputs(root)
        _, refreshed = audit.read_delimited(path)
        assert refreshed[1] == ["changed", "9"]
        outcomes.append({"name": "csv-multiline-cache", "multiline": "preserved", "refresh": "passed"})
    return outcomes


def test_verify_recovery() -> dict:
    with tempfile.TemporaryDirectory(prefix="verify-recovery-") as temporary:
        root = Path(temporary)
        input_dir = root / "input"
        shutil.copytree(EXAMPLE / "input", input_dir)
        analysis_path = root / "analysis.json"
        shutil.copy2(EXAMPLE / "analysis.json", analysis_path)
        output = root / "output"
        assert audit.audit_analysis(input_dir, input_dir / "case.json", analysis_path, root / "work", output) == 0
        result_path = output / "result.json"
        before = result_path.read_bytes()
        missing_work = root / "new" / "nested" / "work"
        assert audit.verify(input_dir, input_dir / "case.json", analysis_path, missing_work, output) == 0
        assert result_path.read_bytes() == before
        exit_code = audit.main(["verify", "--input", str(input_dir), "--case", str(input_dir / "case.json"), "--analysis", str(root / "missing.json"), "--work", str(root / "work2"), "--output", str(output)])
        assert exit_code == 2 and result_path.read_bytes() == before
        return {"name": "verify-recovery", "new_workdir": "passed", "failure_preserved_result": True}


def main() -> int:
    outcomes = test_audit_rules() + test_profiles()
    outcomes.append(test_verify_recovery())
    print(json.dumps({"selftest": "PASS", "checks": len(outcomes), "outcomes": outcomes}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
