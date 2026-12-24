#!/usr/bin/env python3
"""Synthetic candidate method A. Not original-author code."""
import argparse
import csv
import json
from pathlib import Path

ALPHA = 0.5


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data")
    parser.add_argument("--out")
    args, _ = parser.parse_known_args()
    data = Path(args.data) if args.data else Path("data.csv")
    rows = list(csv.DictReader(data.open(encoding="utf-8")))
    acc = sum(float(row["score"]) for row in rows) / len(rows)
    payload = {"method": "method_a", "accuracy": acc, "n": len(rows), "alpha": ALPHA}
    text = json.dumps(payload)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
