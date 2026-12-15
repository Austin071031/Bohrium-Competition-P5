#!/usr/bin/env python3
"""Offline self-test for battery-cycle-provenance.  Uses temporary directories only."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
TOOL = HERE / "plot_cycles.py"
EXAMPLE = HERE.parent / "examples" / "synthetic"
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def run(args, cwd=None):
    return subprocess.run([sys.executable, "-B", str(TOOL), *map(str, args)],
                          text=True, capture_output=True, cwd=cwd, env=ENV)


def read_result(out: Path):
    return json.loads((out / "result.json").read_text(encoding="utf-8"))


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
        r = read_result(out)
        assert r["case_id"] == "synthetic-battery-prov-001"
        assert r["status"] == "partial", r["status"]
        assert abs(r["active_mass"]["grams"] - 0.0032) < 1e-12
        assert abs(r["active_mass_g"] - 0.0032) < 1e-12
        cyc = {c["cycle"]: c for c in r["cycles"]}
        assert 7 not in cyc
        assert cyc[1]["incomplete"] is False
        assert abs(cyc[1]["charge_capacity_mah"] - 0.55) < 1e-9
        assert abs(cyc[1]["discharge_capacity_mah"] - 0.495) < 1e-9
        assert abs(cyc[1]["coulombic_efficiency_percent"] - 90.0) < 1e-9
        assert abs(cyc[2]["retention_percent"] - 100.0) < 1e-9
        assert abs(cyc[12]["retention_percent"] - 94.9449729528073) < 1e-6
        assert cyc[10]["incomplete"] is True and cyc[10]["discharge_capacity_mah"] is None
        assert r["missing_cycles"] == [7]
        assert r["incomplete_cycles"] == [10]
        assert r["missing"]["rows_missing_voltage"] == 1
        assert r["missing"]["rows_missing_capacity"] == 1
        assert r["retention_basis"]["reference_cycle"] == 2
        assert r["capacity_type"] == "discharge"
        assert r["ce_definition"] == "discharge/charge"
        assert r["capacity_mode"] == "reset"
        for key in ("figure", "cycle_metrics", "capacity_type", "retention_basis",
                    "coulombic_efficiency_definition", "missing_data", "status"):
            assert key in r["output_contract"], key
        assert r["output_contract"]["figure"] == "figure.svg"
        assert isinstance(r["output_contract"]["cycle_metrics"], list)
        root = ET.fromstring((out / "figure.svg").read_text(encoding="utf-8"))
        assert root.attrib.get("width") == "760"
        assert any(el.tag.endswith("text") for el in root.iter())
        assert not any(el.tag.endswith("image") for el in root.iter())
        assert (out / "data_audit.json").is_file()
        assert (out / "cycle_metrics.csv").is_file()
        assert (out / "caption.txt").is_file()
        print("ok   example: mass conversion, reset counters, CE/retention, missing cycle, contract")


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
        r = read_result(out)
        assert r["status"] == "success", r["status"]
        c1 = r["cycles"][0]
        assert abs(c1["charge_capacity_mah"] - 0.45) < 1e-9
        assert abs(c1["discharge_capacity_mah"] - 0.42) < 1e-9
        assert abs(c1["discharge_specific_capacity_mah_g"] - 420.0) < 1e-6
        assert abs(c1["coulombic_efficiency_percent"] - 107.14285714285714) < 1e-6
        assert abs(c1["retention_percent"] - 100.0) < 1e-9
        assert r["figure_width"]["attr"] == "640"
        print("ok   summary: two capacity columns, Ah->mAh, charge/discharge CE")


def test_chinese_cumulative_specific():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        header = ["循环圈数", "工步", "电压(mV)", "电流(mA)", "比容量(mAh/g)"]
        rows = []
        counter = 0.0
        for c in range(1, 4):
            # charge 0->150, discharge 150->300, continue the global counter
            rows.append([c, 1, 3600, 0.2, counter])
            rows.append([c, 1, 4200, 0.2, counter + 150])
            rows.append([c, 2, 3700, -0.2, counter + 150])
            rows.append([c, 2, 2800, -0.2, counter + 300])
            counter += 300
        write_csv(d / "data.csv", header, rows)
        write_json(d / "requirements.json", {
            "active_mass_mg": 4.0, "capacity_type": "discharge", "retention_base": "first",
            "ce_definition": "discharge/charge", "target_cycles": [1, 3], "width_mm": 90,
        })
        out = d / "out"
        p = run([d / "data.csv", d / "requirements.json", out])
        assert p.returncode == 0, p.stderr
        r = read_result(out)
        assert r["status"] == "success", r["status"]
        for c in r["cycles"]:
            assert abs(c["charge_specific_capacity_mah_g"] - 150.0) < 1e-6, c
            assert abs(c["discharge_specific_capacity_mah_g"] - 150.0) < 1e-6, c
            assert abs(c["coulombic_efficiency_percent"] - 100.0) < 1e-6, c
        assert r["figure_width"]["attr"] == "90mm"
        assert r["profile_cycles"] == [1, 3]
        print("ok   Chinese headers: cycle alias, global counter, already-specific capacity")


def test_no_phase_or_voltage_order_fallback():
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
        r = read_result(out)
        assert r["status"] == "success", r["status"]
        c1 = r["cycles"][0]
        assert abs(c1["charge_capacity_mah"] - 0.5) < 1e-9
        assert abs(c1["discharge_capacity_mah"] - 0.48) < 1e-9
        assert abs(c1["coulombic_efficiency_percent"] - 96.0) < 1e-9
        assert any("first branch" in a for a in r["assumptions"])
        print("ok   phase inference: step-order fallback is documented as an assumption")


def test_missing_input():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        out = d / "out"
        p = run([d / "absent.csv", d / "absent.json", out])
        assert p.returncode != 0
        r = read_result(out)
        assert r["status"] == "blocked"
        assert (out / "result.json").is_file()
        assert (out / "figure.svg").is_file()
        print("ok   missing input: honest blocked result and non-zero exit")


def test_global_summary_counter():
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
        r = read_result(out)
        c2 = next(c for c in r["cycles"] if c["cycle"] == 2)
        assert abs(c2["discharge_capacity_mah"] - 0.19) < 1e-9, c2
        assert abs(c2["retention_percent"] - 95.0) < 1e-6, c2
        print("ok   summary counter: lifetime counters are differenced, not divided by mass twice")


if __name__ == "__main__":
    for fn in (test_example, test_summary_dual_columns, test_chinese_cumulative_specific,
               test_no_phase_or_voltage_order_fallback, test_missing_input, test_global_summary_counter):
        fn()
    print("ALL battery-cycle-provenance SELFTESTS PASSED (6/6)")
