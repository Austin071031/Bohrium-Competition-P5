#!/usr/bin/env python3
"""Execute an explicit five-split, two-estimator tabular classification protocol.

No split, estimator, hyperparameter, or metric is inferred. The current metric is
accuracy only. The caller must transcribe the task protocol into JSON verbatim.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import json
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def load_class(path: str):
    if not isinstance(path, str) or "." not in path:
        raise ValueError("estimator.class must be a fully qualified class name")
    module_name, class_name = path.rsplit(".", 1)
    return getattr(importlib.import_module(module_name), class_name)


def run_protocol(input_dir: Path, config_path: Path, work_dir: Path) -> dict[str, Any]:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if config.get("protocol") != "five_split_two_estimator_accuracy_v1":
        raise ValueError("unsupported or missing protocol identifier")
    input_dir = input_dir.resolve()
    data_path = (input_dir / config["data_path"]).resolve()
    if input_dir not in data_path.parents:
        raise ValueError("data_path must stay inside the input directory")
    with data_path.open(encoding="utf-8-sig", newline="") as handle:
        source_rows = list(csv.DictReader(handle))
    features = config.get("feature_columns")
    target = config.get("target_column")
    if not isinstance(features, list) or not features or not all(isinstance(item, str) for item in features):
        raise ValueError("feature_columns must be an explicit nonempty string array")
    if not isinstance(target, str) or not target:
        raise ValueError("target_column is required")
    id_column = config.get("id_column")
    if id_column is not None and not isinstance(id_column, str):
        raise ValueError("id_column must be a string when supplied")
    required_columns = set(features + [target] + ([id_column] if id_column else []))
    if not source_rows or not required_columns.issubset(source_rows[0]):
        raise ValueError("input data is empty or required columns are missing")
    identifiers: list[str] = []
    values: dict[str, dict[str, Any]] = {}
    for row_number, row in enumerate(source_rows, 1):
        identifier = str(row[id_column]) if id_column else str(row_number)
        if identifier in values:
            raise ValueError(f"duplicate sample identifier: {identifier}")
        identifiers.append(identifier)
        values[identifier] = {
            "x": [float(row[column]) for column in features],
            "y": row[target],
            "source_row": row_number,
        }
    splits = config.get("splits")
    estimators = config.get("estimators")
    if not isinstance(splits, list) or len(splits) != 5:
        raise ValueError("exactly five explicit split definitions are required")
    if not isinstance(estimators, list) or len(estimators) != 2:
        raise ValueError("exactly two explicit estimator definitions are required")
    split_ids = [str(item.get("split")) for item in splits]
    estimator_names = [str(item.get("name")) for item in estimators]
    if len(set(split_ids)) != 5 or len(set(estimator_names)) != 2:
        raise ValueError("split and estimator names must be unique")
    estimator_classes = []
    for estimator in estimators:
        if "params" not in estimator or not isinstance(estimator["params"], dict):
            raise ValueError("each estimator must explicitly contain a params object")
        estimator_classes.append(load_class(estimator["class"]))
    pair = config.get("pair")
    if not isinstance(pair, dict) or pair.get("left") not in estimator_names or pair.get("right") not in estimator_names:
        raise ValueError("pair.left and pair.right must name the two configured estimators")
    if pair["left"] == pair["right"]:
        raise ValueError("paired estimators must differ")
    prediction_rows: list[dict[str, Any]] = []
    score_rows: list[dict[str, Any]] = []
    split_seeds: dict[str, Any] = {}
    for split in splits:
        split_id = str(split["split"])
        if "seed" not in split:
            raise ValueError(f"split {split_id}: seed must be transcribed explicitly")
        split_seeds[split_id] = split["seed"]
        train_ids = [str(item) for item in split.get("train_ids", [])]
        test_ids = [str(item) for item in split.get("test_ids", [])]
        if not train_ids or not test_ids:
            raise ValueError(f"split {split_id}: train_ids and test_ids must be nonempty")
        if len(set(train_ids)) != len(train_ids) or len(set(test_ids)) != len(test_ids):
            raise ValueError(f"split {split_id}: duplicate train or test sample identifiers")
        if set(train_ids) & set(test_ids):
            raise ValueError(f"split {split_id}: train and test identifiers overlap")
        unknown = (set(train_ids) | set(test_ids)) - set(identifiers)
        if unknown:
            raise ValueError(f"split {split_id}: unknown sample identifiers {sorted(unknown)}")
        x_train = [values[item]["x"] for item in train_ids]
        y_train = [values[item]["y"] for item in train_ids]
        x_test = [values[item]["x"] for item in test_ids]
        for estimator, estimator_class in zip(estimators, estimator_classes):
            name = str(estimator["name"])
            model = estimator_class(**estimator["params"])
            model.fit(x_train, y_train)
            predictions = [str(item) for item in model.predict(x_test)]
            if len(predictions) != len(test_ids):
                raise ValueError(f"split {split_id}/{name}: prediction count mismatch")
            correct_count = 0
            for sample_id, prediction in zip(test_ids, predictions):
                actual = values[sample_id]["y"]
                correct = int(prediction == actual)
                correct_count += correct
                prediction_rows.append({
                    "split": split_id, "seed": split["seed"], "estimator": name,
                    "sample_id": sample_id, "source_row": values[sample_id]["source_row"],
                    "y_true": actual, "y_pred": prediction, "correct": correct,
                })
            score_rows.append({
                "split": split_id, "seed": split["seed"], "estimator": name,
                "n_test": len(test_ids), "n_correct": correct_count,
                "accuracy": correct_count / len(test_ids),
            })
    work_dir.mkdir(parents=True, exist_ok=True)
    predictions_path = work_dir / "iris_predictions.csv"
    scores_path = work_dir / "iris_scores.csv"
    fragment_path = work_dir / "iris_analysis_fragment.json"
    manifest_path = work_dir / "iris_run_manifest.json"
    write_csv(predictions_path, ["split", "seed", "estimator", "sample_id", "source_row", "y_true", "y_pred", "correct"], prediction_rows)
    write_csv(scores_path, ["split", "seed", "estimator", "n_test", "n_correct", "accuracy"], score_rows)
    observations = []
    score_lookup: dict[tuple[str, str], dict[str, Any]] = {}
    for row_number, row in enumerate(score_rows, 1):
        key = (str(row["split"]), str(row["estimator"]))
        score_lookup[key] = row
        observations.append({
            "id": f"SCORE_{row['split']}_{row['estimator']}",
            "protocol_run_id": "iris_accuracy",
            "status": "measured", "derived": True,
            "value": row["accuracy"], "metric": "accuracy", "unit": "fraction",
            "entity": f"split:{row['split']}", "split": str(row["split"]), "seed": row["seed"], "estimator": str(row["estimator"]),
            "derivation": f"actual fit/predict; accuracy={row['n_correct']}/{row['n_test']}; config_sha256={sha256(config_path)}",
            "evidence": [{
                "kind": "work_csv_cell", "path": config["data_path"],
                "extracted_path": str(scores_path), "row": row_number, "column": "accuracy",
                "expected": row["accuracy"],
            }],
        })
    deltas = []
    paired_checks = []
    for split_id in split_ids:
        left = score_lookup[(split_id, str(pair["left"]))]
        right = score_lookup[(split_id, str(pair["right"]))]
        delta = float(left["accuracy"]) - float(right["accuracy"])
        deltas.append(delta)
        paired_checks.append({
            "pair_id": f"PAIR_{split_id}", "claim_id": "paired_accuracy", "protocol_run_id": "iris_accuracy",
            "left_observation_id": f"SCORE_{split_id}_{pair['left']}",
            "right_observation_id": f"SCORE_{split_id}_{pair['right']}",
            "expected_delta": delta,
        })
    fragment = {
        "observations": observations,
        "coverage": [{"id": "split_estimator_scores", "component": "split_estimator_scores", "expected": 10, "accounted": 10,
                      "unit": "split_estimator_scores", "basis": "actual execution of five explicit splits and two explicit estimators", "unresolved": []}],
        "paired_checks": paired_checks,
        "protocol_runs": [{
            "id": "iris_accuracy", "kind": "five_split_two_estimator_accuracy_v1",
            "config_path": str(config_path.resolve()), "manifest_path": str(manifest_path),
            "predictions_path": str(predictions_path), "scores_path": str(scores_path),
            "expected_score_rows": 10, "expected_pairs": 5,
        }],
        "deliverable": {"trends": [{"id": "paired_accuracy", "kind": "paired_comparison", "deltas": deltas,
                                    "statement": f"Per-split accuracy difference: {pair['left']} minus {pair['right']}."}]},
    }
    fragment_path.write_text(json.dumps(fragment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "status": "complete", "protocol": config["protocol"], "metric": "accuracy = n_correct / n_test",
        "config_sha256": sha256(config_path), "data_sha256": sha256(data_path),
        "predictions_sha256": sha256(predictions_path), "scores_sha256": sha256(scores_path),
        "score_rows": len(score_rows), "paired_differences": len(paired_checks),
        "predictions": str(predictions_path), "scores": str(scores_path), "analysis_fragment": str(fragment_path),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", choices=["run"])
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    args = parser.parse_args()
    try:
        manifest = run_protocol(args.input, args.config, args.work)
    except Exception as error:
        print(json.dumps({"run": "fail", "error": str(error)}, ensure_ascii=False))
        return 2
    print(json.dumps({"run": "pass", **manifest}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
