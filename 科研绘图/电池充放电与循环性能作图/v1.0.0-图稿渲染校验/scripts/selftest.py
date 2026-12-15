#!/usr/bin/env python3
"""Offline self-test for battery-figure-forge.  Temporary directories only."""
from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
TOOL = HERE / "plot_cycles.py"
VERIFY = HERE / "verify_figure.py"
EXAMPLE = HERE.parent / "examples" / "synthetic"
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def run(args, cwd=None):
    return subprocess.run([sys.executable, "-B", str(TOOL), *map(str, args)],
                          text=True, capture_output=True, cwd=cwd, env=ENV)


def run_verify(out_dir: Path):
    return subprocess.run([sys.executable, "-B", str(VERIFY), str(out_dir)],
                          text=True, capture_output=True, env=ENV)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(path: Path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def write_json(path: Path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def test_example():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out"
        p = run([EXAMPLE / "data.csv", EXAMPLE / "requirements.json", out])
        assert p.returncode == 0, p.stderr + p.stdout
        r = read_json(out / "result.json")
        assert r["case_id"] == "synthetic-battery-forge-001"
        assert r["status"] == "partial", r["status"]
        assert abs(r["active_mass_g"] - 0.004) < 1e-12
        assert r["capacity_basis"] == "specific"
        assert r["capacity_type"] == "discharge"
        assert r["ce_definition"] == "charge/discharge"
        assert r["retention_basis"]["reference_cycle"] == 1
        cyc = {c["cycle"]: c for c in r["cycles"]}
        assert 4 not in cyc and cyc[6]["incomplete"] is True
        assert abs(cyc[1]["charge_specific_capacity_mah_g"] - 150.0) < 1e-6
        assert abs(cyc[1]["discharge_specific_capacity_mah_g"] - 146.0) < 1e-6
        assert abs(cyc[1]["coulombic_efficiency_percent"] - 150.0 / 146.0 * 100.0) < 1e-6
        assert abs(cyc[5]["retention_percent"] - 138.0 / 146.0 * 100.0) < 1e-6
        assert r["missing_cycles"] == [4]
        assert r["incomplete_cycles"] == [6]
        assert r["missing"]["rows_missing_voltage"] == 1
        assert r["missing"]["rows_missing_capacity"] == 1
        assert r["figure_width"]["attr"] == "170mm"
        assert r["verification"]["passed"] is True
        assert r["verification"]["failed"] == []
        for field in ("figure_svg", "cycle_metrics", "render_spec", "figure_manifest",
                      "verification", "missing_data", "capacity_type", "ce_definition",
                      "retention_reference_cycle", "status"):
            assert field in r["output_contract"], field
            assert field in r, field
        assert r["output_contract"]["figure_svg"] == "figure.svg"
        assert r["output_contract"]["retention_reference_cycle"] == 1
        manifest = read_json(out / "figure_manifest.json")
        assert manifest["width"] == "170mm"
        assert manifest["capacity_series_points"] == 4
        assert manifest["profile_series"]
        root = ET.fromstring((out / "figure.svg").read_text(encoding="utf-8"))
        assert root.attrib.get("width") == "170mm"
        assert any(el.tag.endswith("text") for el in root.iter())
        assert not any(el.tag.endswith("image") for el in root.iter())
        pv = run_verify(out)
        assert pv.returncode == 0, pv.stderr + pv.stdout
        report = read_json(out / "verify_report.json")
        assert report["passed"] is True and report["failed"] == []
        print("ok   example: 170 mm 2x2 figure, read-back verification, list contract")


def test_summary_dual_columns():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        write_csv(d / "data.csv", ["Cycle", "Charge Capacity (Ah)", "Discharge Capacity (Ah)"],
                  [[1, 0.00045, 0.00042], [2, 0.00044, 0.00041], [3, 0.00043, 0.00040]])
        write_json(d / "requirements.json", {
            "active_mass": 0.001, "active_mass_unit": "g", "capacity_type": "discharge",
            "retention_basis": "first", "ce_definition": "charge/discharge", "figure_width": 640,
        })
        out = d / "out"
        p = run([d / "data.csv", d / "requirements.json", out])
        assert p.returncode == 0, p.stderr
        r = read_json(out / "result.json")
        assert r["status"] == "success", r["status"]
        c1 = r["cycles"][0]
        assert abs(c1["charge_capacity_mah"] - 0.45) < 1e-9
        assert abs(c1["discharge_capacity_mah"] - 0.42) < 1e-9
        assert abs(c1["discharge_specific_capacity_mah_g"] - 420.0) < 1e-6
        assert abs(c1["coulombic_efficiency_percent"] - 107.14285714285714) < 1e-6
        assert r["verification"]["passed"] is True
        assert read_json(out / "figure_manifest.json")["width"] == "640"
        print("ok   summary: dual capacity columns, Ah -> mAh, charge/discharge CE, verify")


def test_order_fallback():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        write_csv(d / "data.csv", ["Cycle", "Step", "Capacity (mAh)"],
                  [[1, 1, 0.5], [1, 2, 0.48], [2, 1, 0.49], [2, 2, 0.47]])
        write_json(d / "requirements.json", {
            "active_mass": 2.0, "active_mass_unit": "mg", "capacity_type": "discharge",
            "retention_basis": 1, "ce_definition": "discharge/charge",
        })
        out = d / "out"
        p = run([d / "data.csv", d / "requirements.json", out])
        assert p.returncode == 0, p.stderr
        r = read_json(out / "result.json")
        assert r["status"] == "success", r["status"]
        c1 = r["cycles"][0]
        assert abs(c1["charge_capacity_mah"] - 0.5) < 1e-9
        assert abs(c1["discharge_capacity_mah"] - 0.48) < 1e-9
        assert abs(c1["coulombic_efficiency_percent"] - 96.0) < 1e-9
        assert any("first branch" in a for a in r["assumptions"])
        assert r["verification"]["passed"] is True
        print("ok   phase fallback: step order is documented and figure still verifies")


def test_lifetime_summary():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        write_csv(d / "data.csv",
                  ["Cycle", "Charge Capacity (Ah)", "Discharge Capacity (Ah)"],
                  [[1, 0.00020, 0.00020], [2, 0.00039, 0.00039],
                   [3, 0.00057, 0.00057], [4, 0.00074, 0.00074]])
        write_json(d / "requirements.json", {
            "active_mass": 0.002, "active_mass_unit": "g", "capacity_type": "discharge",
            "retention_basis": 1, "ce_definition": "discharge/charge", "capacity_mode": "lifetime",
        })
        out = d / "out"
        p = run([d / "data.csv", d / "requirements.json", out])
        assert p.returncode == 0, p.stderr
        r = read_json(out / "result.json")
        c2 = next(c for c in r["cycles"] if c["cycle"] == 2)
        assert abs(c2["discharge_capacity_mah"] - 0.19) < 1e-9
        assert abs(c2["retention_percent"] - 95.0) < 1e-6
        assert r["verification"]["passed"] is True
        print("ok   lifetime summary: counter is differenced once before mass normalisation")


def test_missing_input():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        out = d / "out"
        p = run([d / "absent.csv", d / "absent.json", out])
        assert p.returncode != 0
        r = read_json(out / "result.json")
        assert r["status"] == "blocked"
        assert (out / "figure.svg").is_file()
        assert (out / "verify_report.json").is_file()
        assert read_json(out / "verify_report.json")["passed"] is False
        print("ok   missing input: blocked result, minimal SVG and explicit failed verification")


def test_tamper_detection():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out"
        p = run([EXAMPLE / "data.csv", EXAMPLE / "requirements.json", out])
        assert p.returncode == 0, p.stderr
        bad = Path(tmp) / "bad"
        shutil.copytree(out, bad)
        svg = (bad / "figure.svg").read_text(encoding="utf-8")
        assert 'width="170mm"' in svg
        (bad / "figure.svg").write_text(svg.replace('width="170mm"', 'width="999mm"', 1), encoding="utf-8")
        pv = run_verify(bad)
        assert pv.returncode != 0, pv.stdout + pv.stderr
        report = read_json(bad / "verify_report.json")
        assert report["passed"] is False
        assert "width_matches_target" in report["failed"]
        print("ok   tamper: a changed SVG width is caught by the independent read-back")


if __name__ == "__main__":
    for fn in (test_example, test_summary_dual_columns, test_order_fallback,
               test_lifetime_summary, test_missing_input, test_tamper_detection):
        fn()
    print("ALL battery-figure-forge SELFTESTS PASSED (6/6)")
