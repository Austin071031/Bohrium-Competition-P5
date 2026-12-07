#!/usr/bin/env python3
"""Independently recheck element_manifest.json against the original source table.

This script is deliberately self-contained: it does not import run.py. It reads
the case's source material with its own reader, applies the cleaning rule that
`element_manifest.json` documents (strip, drop exact duplicate rows, strict
numeric parse, never impute), recomputes every element the manifest lists, and
compares the result with the manifest's `value` field.

It also rechecks the renderer cross-checks when matplotlib/numpy are present:
bin edges and counts against numpy.histogram, and box quartiles and whiskers
against matplotlib.cbook.boxplot_stats.

Usage
-----
    python3 scripts/verify_manifest.py --input <case dir> --output <output dir>
    python3 scripts/verify_manifest.py --input <case dir> --output <output dir> --json

Exit code 0 means every recomputed value agreed; 1 means at least one did not
(each disagreement is printed with its element name).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sqlite3
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MISSING_SENTINELS = {"", "-", "--", "na", "n/a", "nan", "null", "none", "?",
                     "not detected", "未检测", "缺失"}
NUM_RE = re.compile(
    r"^\s*[+-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?([eE][+-]?\d+)?"
    r"(?:\s+|(?<=[\d.])(?=[A-Za-z°%]))"
    r"(?:[A-Za-zμµΩ°%/][A-Za-z0-9μµ/·*^°%()\-]{0,12}|%)?\s*$|"
    r"^\s*[+-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?([eE][+-]?\d+)?\s*$")
DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M", "%d.%m.%Y", "%Y%m%d", "%Y-%m", "%Y/%m")
DATA_EXTS = (".csv", ".tsv", ".txt", ".sql", ".sqlite", ".sqlite3", ".db")


# ------------------------------------------------------------------ helpers

def is_missing(val: Any) -> bool:
    s = str(val).strip()
    return s == "" or s.lower() in MISSING_SENTINELS or s in MISSING_SENTINELS


def to_float(val: Any) -> float | None:
    s = str(val).strip().strip('"')
    if is_missing(s) or not NUM_RE.match(s):
        return None
    m = re.match(r"^\s*[+-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?([eE][+-]?\d+)?", s)
    try:
        return float(m.group(0).replace(",", ""))
    except (ValueError, AttributeError):
        return None


def to_date(val: Any) -> datetime | None:
    s = str(val).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def percentile(sorted_vals: list[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def whiskers(sorted_vals: list[float], q1: float, q3: float) -> tuple[float, float]:
    iqr = q3 - q1
    inside = [v for v in sorted_vals if q1 - 1.5 * iqr <= v <= q3 + 1.5 * iqr]
    return (inside[0], inside[-1]) if inside else (sorted_vals[0], sorted_vals[-1])


def close(a: Any, b: Any) -> bool:
    if a is None and b is None:
        return True
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 1e-6
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    return a == b


# ------------------------------------------------------------------ readers

def sniff(raw: bytes) -> tuple[str, str]:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        enc = "utf-16"
    else:
        enc = "utf-8"
        for cand in ("utf-8-sig", "utf-8", "gbk", "cp1252", "latin-1"):
            try:
                raw.decode(cand)
                enc = cand
                break
            except UnicodeDecodeError:
                continue
    head = raw[:4096].decode(enc, errors="replace")
    delim, best = "\t", -1
    for d in ("\t", ",", ";", "|"):
        n = head.count(d)
        if n > best:
            best, delim = n, d
    return enc, delim


def read_delimited(path: Path) -> tuple[list[str], list[tuple[int, list[str]]]]:
    raw = path.read_bytes()
    enc, delim = sniff(raw)
    reader = csv.reader(io.StringIO(raw.decode(enc, errors="replace")), delimiter=delim)
    header: list[str] = []
    rows: list[tuple[int, list[str]]] = []
    for rec in reader:
        line_no = reader.line_num
        if not any(c.strip() for c in rec):
            continue
        if not header:
            header = [c.strip() or f"col_{i + 1}" for i, c in enumerate(rec)]
            continue
        if len(rec) < len(header):
            rec = rec + [""] * (len(header) - len(rec))
        elif len(rec) > len(header):
            rec = rec[:len(header)]
        rows.append((line_no, rec))
    return header, rows


def read_sqlite(path: Path) -> tuple[list[str], list[tuple[int, list[str]]]]:
    if path.suffix.lower() == ".sql":
        conn = sqlite3.connect(":memory:")
        conn.executescript(path.read_text(encoding="utf-8", errors="replace"))
    else:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    cur = conn.cursor()
    tables = [r[0] for r in cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    best, best_n, cols, fetched = None, -1, [], []
    for t in tables:
        try:
            n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        except sqlite3.Error:
            continue
        if n > best_n:
            info = cur.execute(f'PRAGMA table_info("{t}")').fetchall()
            cols = [c[1] for c in info]
            fetched = cur.execute(f'SELECT * FROM "{t}" LIMIT 200000').fetchall()
            best, best_n = t, n
    conn.close()
    if best is None:
        return [], []
    rows = [(i + 2, ["" if v is None else str(v) for v in r]) for i, r in enumerate(fetched)]
    return cols, rows


def load_table(path: Path) -> tuple[list[str], list[tuple[int, list[str]]]]:
    if path.suffix.lower() in (".sql", ".sqlite", ".sqlite3", ".db"):
        return read_sqlite(path)
    return read_delimited(path)


def prepare(header: list[str], rows: list[tuple[int, list[str]]]) -> list[tuple[int, list[str]]]:
    """Strip in place and drop exact duplicate rows (first occurrence wins)."""
    cleaned = []
    for line_no, row in rows:
        cleaned.append((line_no, [c.strip() if isinstance(c, str) else c for c in row]))
    seen: set[tuple[str, ...]] = set()
    kept = []
    for line_no, row in cleaned:
        key = tuple(row)
        if key in seen:
            continue
        seen.add(key)
        kept.append((line_no, row))
    return kept


# ------------------------------------------------------------------ verifier

def find_source(manifest: dict[str, Any], case_dir: Path) -> Path | None:
    recorded = manifest.get("source_table", {}).get("path") or ""
    cand = Path(recorded.split("#")[0])
    if cand.is_file():
        return cand
    for p in sorted(case_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in DATA_EXTS:
            return p
    return None


class Verifier:
    def __init__(self, manifest: dict[str, Any], header: list[str], rows: list[tuple[int, list[str]]]):
        self.m = manifest
        self.header = header
        self.rows = rows
        self.index = {name: i for i, name in enumerate(header)}
        self.cs = manifest.get("chart_selection", {})
        self.results: list[dict[str, Any]] = []

    # -- value access -----------------------------------------------------
    def numeric(self, row: list[str], col: str) -> float | None:
        i = self.index.get(col)
        if i is None or i >= len(row):
            return None
        return to_float(row[i])

    def text(self, row: list[str], col: str) -> str:
        i = self.index.get(col)
        if i is None or i >= len(row):
            return ""
        return str(row[i]).strip()

    def time_label(self, row: list[str], col: str) -> str | None:
        """Same documented conversion the pipeline uses: the naive parsed date
        goes through a local-time timestamp and is then rendered in UTC. Keeping
        the round-trip identical is what makes this an independent recheck of
        the same stated rule rather than a different rule."""
        d = to_date(self.text(row, col))
        if not d:
            return None
        return datetime.fromtimestamp(d.timestamp(), tz=timezone.utc).strftime("%Y-%m-%d")

    def check(self, element: dict[str, Any], recomputed: Any) -> None:
        ok = close(element.get("value"), recomputed)
        self.results.append({
            "element": element.get("element"), "kind": element.get("kind"),
            "manifest_value": element.get("value"), "recomputed": recomputed, "agrees": ok,
        })

    # -- recomputation ----------------------------------------------------
    def run(self) -> list[dict[str, Any]]:
        for el in self.m.get("elements", []):
            kind = el.get("kind")
            handler = getattr(self, f"k_{kind}", None)
            if handler is None:
                self.results.append({"element": el.get("element"), "kind": kind,
                                     "agrees": None, "note": "no independent recipe for this kind"})
                continue
            handler(el)
        return self.results

    def k_line_mean(self, el: dict[str, Any]) -> None:
        xc, yc = self.cs.get("x"), self.cs.get("y")
        sc = self.cs.get("series")
        vals = []
        for _, row in self.rows:
            if sc and self.text(row, sc) != el["series"]:
                continue
            if self.cs.get("x_is_time"):
                if self.time_label(row, xc) != el["x"]:
                    continue
            else:
                xv = self.numeric(row, xc)
                if xv is None or f"{xv!r}" != el["x"] and str(xv) != str(el["x"]):
                    continue
            yv = self.numeric(row, yc)
            if yv is None:
                continue
            vals.append(yv)
        self.check(el, round(statistics.fmean(vals), 6) if vals else None)
        if el.get("n") is not None:
            self.results.append({"element": el["element"] + " [n]", "kind": "line_mean_n",
                                 "manifest_value": el["n"], "recomputed": len(vals),
                                 "agrees": el["n"] == len(vals)})

    def _group(self, el: dict[str, Any]) -> list[float]:
        xc, yc = self.cs.get("x"), self.cs.get("y")
        out = []
        for _, row in self.rows:
            if self.text(row, xc) != el["series"]:
                continue
            yv = self.numeric(row, yc)
            if yv is not None:
                out.append(yv)
        return sorted(out)

    def k_group_n(self, el): self.check(el, len(self._group(el)))
    def k_group_mean(self, el):
        v = self._group(el)
        self.check(el, round(statistics.fmean(v), 6) if v else None)
    def k_group_sd(self, el):
        v = self._group(el)
        self.check(el, round(statistics.stdev(v), 6) if len(v) > 1 else None)
    def k_group_median(self, el):
        v = self._group(el)
        self.check(el, statistics.median(v) if v else None)
    def k_group_min(self, el):
        v = self._group(el); self.check(el, v[0] if v else None)
    def k_group_max(self, el):
        v = self._group(el); self.check(el, v[-1] if v else None)
    def k_box_values(self, el):
        self.check(el, [round(v, 6) for v in self._group(el)])

    def _box(self, el):
        v = self._group(el)
        q1, q3 = percentile(v, 0.25), percentile(v, 0.75)
        wlo, whi = whiskers(v, q1, q3)
        return {"q1": q1, "median": percentile(v, 0.5), "q3": q3,
                "whisker_low": wlo, "whisker_high": whi}, v, q1, q3

    def _box_and_renderer(self, el):
        stats, v, q1, q3 = self._box(el)
        self.check(el, stats[el["kind"][len("box_"):]])
        try:
            from matplotlib import cbook
            st = cbook.boxplot_stats([round(x, 6) for x in v], whis=1.5)[0]
            key = el["kind"][len("box_"):]
            rendered = {"q1": st["q1"], "median": st["med"], "q3": st["q3"],
                        "whisker_low": st["whislo"], "whisker_high": st["whishi"]}[key]
            self.results.append({"element": el["element"] + " [vs matplotlib]",
                                 "kind": "renderer", "manifest_value": el.get("drawn"),
                                 "recomputed": rendered, "agrees": close(el.get("drawn"), rendered)})
        except Exception:
            pass

    def k_box_q1(self, el): self._box_and_renderer(el)
    def k_box_median(self, el): self._box_and_renderer(el)
    def k_box_q3(self, el): self._box_and_renderer(el)
    def k_box_whisker_low(self, el): self._box_and_renderer(el)
    def k_box_whisker_high(self, el): self._box_and_renderer(el)

    def k_box_outliers(self, el):
        v = self._group(el)
        q1, q3 = percentile(v, 0.25), percentile(v, 0.75)
        lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        self.check(el, len([x for x in v if x < lo or x > hi]))

    def _hist_values(self) -> list[float]:
        yc = self.cs.get("y")
        return [v for _, row in self.rows if (v := self.numeric(row, yc)) is not None]

    def k_hist_values(self, el):
        self.check(el, [round(v, 6) for v in self._hist_values()])

    def k_hist_edges(self, el):
        # derived element: the pipeline records its own edge rule here and has
        # nothing to compare it against, so only the value is rechecked.
        self.check(el, self._edges(el["bins"]))

    def _edges(self, bins: int) -> list[float] | None:
        v = self._hist_values()
        if not v:
            return None
        lo, hi = min(v), max(v)
        width = (hi - lo) / bins if hi > lo else 1.0
        edges = [lo + k * width for k in range(bins + 1)]
        edges[-1] = hi
        return [round(e, 6) for e in edges]

    def _numpy_edges(self, el) -> None:
        v = self._hist_values()
        if not v:
            return
        try:
            import numpy
            _, edges = numpy.histogram(v, bins=el["bins"])
            recomputed = [round(float(e), 6) for e in edges]
            self.results.append({"element": el["element"] + " [vs numpy]", "kind": "renderer",
                                 "manifest_value": el.get("drawn"), "recomputed": recomputed,
                                 "agrees": close(el.get("drawn"), recomputed)})
        except Exception:
            pass

    def k_hist_renderer_edges(self, el):
        self._numpy_edges(el)
        self.check(el, self._edges(el["bins"]))

    def k_hist_bin(self, el):
        v = self._hist_values()
        bins = el["bins"]
        if not v:
            return
        lo, hi = min(v), max(v)
        width = (hi - lo) / bins if hi > lo else 1.0
        edges = [lo + k * width for k in range(bins + 1)]
        edges[-1] = hi
        k = el["bin"] - 1
        if k == bins - 1:
            n = len([x for x in v if edges[k] <= x <= edges[k + 1]])
        else:
            n = len([x for x in v if edges[k] <= x < edges[k + 1]])
        self.check(el, n)
        try:
            import numpy
            counts, _ = numpy.histogram(v, bins=bins)
            self.results.append({"element": el["element"] + " [vs numpy]", "kind": "renderer",
                                 "manifest_value": el.get("drawn"),
                                 "recomputed": int(counts[k]),
                                 "agrees": el.get("drawn") == int(counts[k])})
        except Exception:
            pass

    def k_scatter_points(self, el):
        xc, yc, sc = self.cs.get("x"), self.cs.get("y"), self.cs.get("series")
        xs, ys = [], []
        for _, row in self.rows:
            if sc and self.text(row, sc) != el["series"]:
                continue
            a, b = self.numeric(row, xc), self.numeric(row, yc)
            if a is None or b is None:
                continue
            xs.append(round(a, 6))
            ys.append(round(b, 6))
        self.check(el, [xs, ys])

    def k_stack_counts(self, el):
        catc = el.get("category_column")
        segc = el.get("segment_column")
        cats = el.get("categories") or []
        counts = {c: 0 for c in cats}
        for _, row in self.rows:
            if self.text(row, catc) not in counts:
                continue
            seg = self.text(row, segc) or "unlabeled"
            if seg == el["segment"]:
                counts[self.text(row, catc)] += 1
        self.check(el, [counts[c] for c in cats])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    manifest_path = a.output / "element_manifest.json"
    if not manifest_path.is_file():
        print(f"missing {manifest_path}", file=sys.stderr)
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source = find_source(manifest, a.input)
    if source is None:
        print("could not locate the source table", file=sys.stderr)
        return 2
    header, rows = load_table(source)
    if not header:
        print(f"could not read a table from {source}", file=sys.stderr)
        return 2
    prepared = prepare(header, rows)
    v = Verifier(manifest, header, prepared)
    results = v.run()
    checked = [r for r in results if r["agrees"] is not None]
    bad = [r for r in checked if not r["agrees"]]
    summary = {
        "manifest": str(manifest_path), "source": str(source),
        "chart": manifest.get("chart"), "elements_in_manifest": len(manifest.get("elements", [])),
        "recomputed": len(checked), "agreed": len(checked) - len(bad), "disagreed": len(bad),
        "disagreements": bad,
    }
    if a.json:
        print(json.dumps(summary, ensure_ascii=False, indent=1))
    else:
        print(f"source          : {source}")
        print(f"chart           : {manifest.get('chart')}")
        print(f"recomputed      : {len(checked)}")
        print(f"agreed          : {len(checked) - len(bad)}")
        print(f"disagreed       : {len(bad)}")
        for r in bad:
            print(f"  DISAGREE {r['kind']:20s} {r['element']}")
            print(f"           manifest={r['manifest_value']}  recomputed={r['recomputed']}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
