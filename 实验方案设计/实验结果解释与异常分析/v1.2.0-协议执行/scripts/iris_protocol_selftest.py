#!/usr/bin/env python3
"""Deterministic synthetic test for the explicit Iris-style protocol runner."""
from __future__ import annotations

import copy
import csv
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("iris_protocol", HERE / "iris_protocol.py")
runner = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(runner)
AUDIT_SPEC = importlib.util.spec_from_file_location("audit_for_iris", HERE / "provenance_audit.py")
audit = importlib.util.module_from_spec(AUDIT_SPEC)
assert AUDIT_SPEC.loader is not None
AUDIT_SPEC.loader.exec_module(audit)

DUMMY_MODULE = '''\
class Constant:
    def __init__(self, label):
        self.label = label
    def fit(self, x, y):
        return self
    def predict(self, x):
        return [self.label for _ in x]
class Threshold:
    def __init__(self, threshold, low, high):
        self.threshold = threshold
        self.low = low
        self.high = high
    def fit(self, x, y):
        return self
    def predict(self, x):
        return [self.low if row[0] < self.threshold else self.high for row in x]
'''


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="iris-protocol-") as temporary:
        root = Path(temporary)
        input_dir = root / "input"
        work = root / "work"
        input_dir.mkdir()
        work.mkdir()
        (root / "dummy_estimators.py").write_text(DUMMY_MODULE, encoding="utf-8")
        sys.path.insert(0, str(root))
        data_path = input_dir / "iris.csv"
        with data_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["sample_id", "x", "target"])
            for index in range(1, 13):
                writer.writerow([f"S{index}", index, "low" if index <= 6 else "high"])
        config = {
            "protocol": "five_split_two_estimator_accuracy_v1",
            "data_path": "iris.csv", "id_column": "sample_id",
            "feature_columns": ["x"], "target_column": "target",
            "estimators": [
                {"name": "constant", "class": "dummy_estimators.Constant", "params": {"label": "low"}},
                {"name": "threshold", "class": "dummy_estimators.Threshold", "params": {"threshold": 6.5, "low": "low", "high": "high"}},
            ],
            "pair": {"left": "threshold", "right": "constant"},
            "splits": [],
        }
        for split_index in range(5):
            first = split_index * 2 + 1
            test = [f"S{first}", f"S{first + 1}"]
            config["splits"].append({
                "split": str(split_index + 1), "seed": 100 + split_index,
                "train_ids": [f"S{index}" for index in range(1, 13) if f"S{index}" not in test],
                "test_ids": test,
            })
        config_path = work / "iris_protocol.json"
        config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
        manifest = runner.run_protocol(input_dir, config_path, work)
        assert manifest["score_rows"] == 10 and manifest["paired_differences"] == 5
        fragment = json.loads((work / "iris_analysis_fragment.json").read_text(encoding="utf-8"))
        assert len(fragment["observations"]) == 10 and len(fragment["paired_checks"]) == 5
        # Independent arithmetic: each threshold test pair is entirely correct;
        # the constant classifier is correct only when both samples are low.
        expected_threshold = [1.0] * 5
        expected_constant = [1.0, 1.0, 1.0, 0.0, 0.0]
        score_lookup = {(item["split"], item["estimator"]): item for item in csv.DictReader((work / "iris_scores.csv").open(encoding="utf-8"))}
        for split_index in range(5):
            split = str(split_index + 1)
            assert float(score_lookup[(split, "threshold")]["accuracy"]) == expected_threshold[split_index]
            assert float(score_lookup[(split, "constant")]["accuracy"]) == expected_constant[split_index]
            assert fragment["paired_checks"][split_index]["expected_delta"] == expected_threshold[split_index] - expected_constant[split_index]
        inventory = audit.inventory_inputs(input_dir)
        inventory_map = {item["path"]: item for item in inventory["files"]}
        first_anchor = fragment["observations"][0]["evidence"][0]
        checked = audit.check_anchor(first_anchor, input_dir, inventory_map, "score", work)
        assert checked["status"] == "pass", checked
        # A tampered generated score must not remain source/value bound.
        score_path = work / "iris_scores.csv"
        original_scores = score_path.read_bytes()
        rows = list(csv.reader(original_scores.decode("utf-8").splitlines()))
        rows[1][-1] = "0.25"
        score_path.write_text("\n".join(",".join(row) for row in rows) + "\n", encoding="utf-8")
        audit.inventory_inputs(input_dir)  # normal run boundary refreshes path-keyed caches
        tampered = audit.check_anchor(first_anchor, input_dir, inventory_map, "tampered-score", work)
        assert tampered["status"] == "fail" and tampered.get("actual") == "0.25", tampered
        score_path.write_bytes(original_scores)
        # Duplicate test indices and train/test overlap must be rejected.
        bad = copy.deepcopy(config)
        bad["splits"][0]["test_ids"] = ["S1", "S1"]
        bad_path = root / "bad.json"
        bad_path.write_text(json.dumps(bad), encoding="utf-8")
        try:
            runner.run_protocol(input_dir, bad_path, root / "bad-work")
            raise AssertionError("duplicate test IDs were accepted")
        except ValueError as error:
            assert "duplicate train or test" in str(error)
        bad = copy.deepcopy(config)
        bad["splits"][0]["train_ids"].append("S1")
        bad_path.write_text(json.dumps(bad), encoding="utf-8")
        try:
            runner.run_protocol(input_dir, bad_path, root / "overlap-work")
            raise AssertionError("train/test overlap was accepted")
        except ValueError as error:
            assert "overlap" in str(error)
        # Rerun in the same work root and compare every deterministic product.
        same_root_before = {name: (work / name).read_bytes() for name in ["iris_predictions.csv", "iris_scores.csv", "iris_analysis_fragment.json", "iris_run_manifest.json"]}
        runner.run_protocol(input_dir, config_path, work)
        for name, content in same_root_before.items():
            assert (work / name).read_bytes() == content, name
        # Across roots, path-independent numerical products remain identical.
        rerun = root / "rerun"
        runner.run_protocol(input_dir, config_path, rerun)
        for name in ["iris_predictions.csv", "iris_scores.csv"]:
            assert (work / name).read_bytes() == (rerun / name).read_bytes(), name
        # Merge into a complete analysis and exercise the real run/verify path.
        example = HERE.parent / "examples" / "synthetic"
        for name in ["case.json", "task.md", "measurements.csv", "device_log.json"]:
            shutil.copyfile(example / "input" / name, input_dir / name)
        analysis = json.loads((example / "analysis.json").read_text(encoding="utf-8"))
        fragment = json.loads((work / "iris_analysis_fragment.json").read_text(encoding="utf-8"))
        analysis["observations"] = analysis["observations"] + fragment["observations"]
        analysis["coverage"] = analysis["coverage"] + fragment["coverage"]
        analysis["paired_checks"] = analysis.get("paired_checks", []) + fragment["paired_checks"]
        analysis["protocol_runs"] = fragment["protocol_runs"]
        analysis["baselines"] = []
        analysis["anomaly_rules"] = []
        analysis["sources"] = [{"path": name} for name in ["case.json", "task.md", "measurements.csv", "device_log.json", "iris.csv"]]
        analysis["deliverable"]["anomalies"] = []
        analysis["deliverable"]["trends"] = analysis["deliverable"]["trends"] + fragment["deliverable"]["trends"]
        analysis_path = work / "analysis.json"
        analysis_path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
        integrated_output = root / "integrated-output"
        integrated_code = audit.audit_analysis(input_dir, input_dir / "case.json", analysis_path, work, integrated_output)
        if integrated_code:
            print((integrated_output / "provenance_audit.json").read_text(encoding="utf-8"))
        assert integrated_code == 0
        assert audit.verify(input_dir, input_dir / "case.json", analysis_path, work, integrated_output) == 0
        integrated_result = json.loads((integrated_output / "result.json").read_text(encoding="utf-8"))
        assert integrated_result["status"] == "complete"
        assert len(analysis["coverage"]) == 2  # additive merge preserves the original coverage record
        paired_trend = next(item for item in integrated_result["trends"] if item["id"] == "paired_accuracy")
        assert len(paired_trend["deltas"]) == 5
        # Declared coverage cannot hide omitted score rows or pairs.
        truncated = copy.deepcopy(analysis)
        score_ids = [item["id"] for item in fragment["observations"]]
        keep = set(score_ids[:2])
        truncated["observations"] = [item for item in truncated["observations"] if item.get("protocol_run_id") != "iris_accuracy" or item["id"] in keep]
        truncated["paired_checks"] = [item for item in truncated["paired_checks"] if item.get("protocol_run_id") != "iris_accuracy"]
        truncated["deliverable"]["trends"] = [item for item in truncated["deliverable"]["trends"] if item["id"] != "paired_accuracy"]
        truncated_path = work / "truncated_analysis.json"
        truncated_path.write_text(json.dumps(truncated, ensure_ascii=False), encoding="utf-8")
        truncated_code = audit.audit_analysis(input_dir, input_dir / "case.json", truncated_path, work, root / "truncated-output")
        assert truncated_code == 2
        # Changing the current protocol after a successful run must invalidate verify.
        original_config_bytes = config_path.read_bytes()
        changed_config = copy.deepcopy(config)
        changed_config["estimators"][0]["class"] = "does_not_exist.NotAClass"
        config_path.write_text(json.dumps(changed_config), encoding="utf-8")
        original_result_bytes = (integrated_output / "result.json").read_bytes()
        assert audit.verify(input_dir, input_dir / "case.json", analysis_path, work, integrated_output) == 2
        assert (integrated_output / "result.json").read_bytes() == original_result_bytes
        config_path.write_bytes(original_config_bytes)
        assert audit.verify(input_dir, input_dir / "case.json", analysis_path, work, integrated_output) == 0
        print(json.dumps({
            "protocol_selftest": "PASS", "score_rows": 10, "paired_differences": 5,
            "independent_scores": expected_constant, "tampered_score": "rejected",
            "duplicate_test_ids": "rejected", "train_test_overlap": "rejected",
            "rerun": "deterministic", "integrated_run_verify": "complete/pass",
            "additive_merge": "preserved", "omitted_scores_pairs": "rejected",
            "changed_current_config": "rejected", "result_preservation": "passed",
        }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
