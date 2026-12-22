#!/usr/bin/env python3
"""Synthetic candidate method B. Not original-author code."""
import argparse
import csv
import json
from pathlib import Path

BASELINE = 0.0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data")
    parser.add_argument("--out")
    args, _ = parser.parse_known_args()
    data = Path(args.data) if args.data else Path("data.csv")
    rows = list(csv.DictReader(data.open(encoding="utf-8")))
    acc = sum(float(row["baseline"]) for row in rows) / len(rows)
    payload = {"method": "method_b", "accuracy": acc, "n": len(rows), "baseline": BASELINE}
    text = json.dumps(payload)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
