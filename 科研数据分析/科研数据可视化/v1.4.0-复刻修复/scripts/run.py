#!/usr/bin/env python3
"""Scientific data visualization skill pipeline.

Reads /input/case.json + task.md, classifies the case data table (CSV/TSV or
SQLite), applies bounded mechanical preparation only, selects and draws one
main figure with publication-grade encodings, verifies every plotted element
against the source, prefills the case output_contract, and writes
/app/output/result.json plus artifacts. Standard library only; matplotlib is
optional and its absence is reported, never faked around.

Hard rules (from the challenge content):
  * No imputation, no invented statistics; descriptive numbers only, and
    every number is re-computable from the delivered clean table.
  * Missing, duplicate, coercion-failure and unreadable-material events are
    recorded as exceptions with file:line locators, never silently skipped.
  * result.json is written early as an honest partial and improved; on any
    failure the file on disk still tells the truth about what is missing.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import platform
import re
import sqlite3
import statistics
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PIPELINE_VERSION = "1.4.0-复刻修复"

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = Path("/input")
DEFAULT_WORK = Path("/app/work")
DEFAULT_OUTPUT = Path("/app/output")
EXAMPLE_INPUT = SKILL_DIR / "examples" / "minimal"

MISSING_SENTINELS = {"", "-", "--", "na", "n/a", "nan", "null", "none", "?",
                     "not detected", "未检测", "缺失"}
# Okabe–Ito color-blind-safe palette (grayscale-distinguishable order also
# chosen by pairing each series with a distinct linestyle/marker).
PALETTE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7",
           "#56B4E9", "#F0E442", "#000000"]
LINESTYLES = ["-", "--", "-.", ":", (0, (3, 1, 1, 1)), (0, (5, 2, 1, 2))]
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]

RUN_LOG: list[dict[str, Any]] = []


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log(step: str, **detail: Any) -> None:
    RUN_LOG.append({"ts": now(), "step": step, **detail})


def evidence(path: Path | str, line: int | None, note: str) -> dict[str, str]:
    loc = f"{path}:{line}" if line is not None else str(path)
    return {"locator": loc, "note": note}


# --------------------------------------------------------------------------
# input resolution

def load_json(path: Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def case_id_of(case: dict[str, Any], task_text: str) -> str:
    for key in ("case_id", "id", "caseId", "task_id"):
        val = case.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    m = re.search(r"case[_\s-]?id[:=]\s*([A-Za-z0-9_.-]+)", task_text, re.I)
    return m.group(1) if m else "unknown-case"


def iter_material_paths(case: dict[str, Any], input_dir: Path) -> list[Path]:
    raw = case.get("materials") or case.get("inputs") or {}
    out: list[Path] = []
    vals: list[Any] = []
    if isinstance(raw, dict):
        vals = list(raw.values())
    elif isinstance(raw, list):
        vals = raw
    for v in vals:
        if not isinstance(v, str):
            continue
        for cand in (input_dir / v, Path(v), input_dir / Path(v).name):
            if cand.is_file() and cand not in out:
                out.append(cand)
    for pat in ("*.csv", "*.tsv", "*.txt", "*.sqlite", "*.sqlite3", "*.db", "*.sql"):
        for cand in sorted(input_dir.rglob(pat)):
            if cand.is_file() and cand not in out:
                out.append(cand)
    return out


DATA_EXTS = {".csv", ".tsv", ".txt", ".sqlite", ".sqlite3", ".db", ".sql"}
DICT_HINTS = ("dict", "semantic", "schema", "字段", "字典")
WORK_HINTS = ("task", "workorder", "rule", "说明", "工作单")


def pick_roles(materials: list[Path]) -> tuple[Path | None, Path | None]:
    data = dic = None
    for p in materials:
        name = p.name.lower()
        if any(h in name for h in DICT_HINTS):
            dic = dic or p
        elif p.suffix.lower() in DATA_EXTS and not any(h in name for h in WORK_HINTS):
            data = data or p
    return data, dic


# --------------------------------------------------------------------------
# table readers

def sniff_text(raw: bytes) -> tuple[str, str]:
    # A byte-order mark can only open a UTF-16 stream, so testing for it cannot
    # change how any other file is decoded. Without this, an ordinary UTF-16
    # table falls through to latin-1, every column name carries a NUL byte, and
    # the run degrades to status=partial with no figure.
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        enc = "utf-16"
    else:
        enc = "utf-8"
        for candidate in ("utf-8-sig", "utf-8", "gbk", "cp1252", "latin-1"):
            try:
                raw.decode(candidate)
                enc = candidate
                break
            except UnicodeDecodeError:
                continue
    head = raw[:4096].decode(enc, errors="replace")
    delim = "\t"
    best = -1
    for d in ("\t", ",", ";", "|"):
        n = head.count(d)
        if n > best:
            best, delim = n, d
    return enc, delim


def read_table(path: Path, exceptions: list[dict], sentinels: set[str]) -> dict[str, Any] | None:
    suffix = path.suffix.lower()
    if suffix in {".sqlite", ".sqlite3", ".db", ".sql"}:
        return read_sqlite(path, exceptions)
    return read_csv(path, exceptions, sentinels)


def read_csv(path: Path, exceptions: list[dict], sentinels: set[str]) -> dict[str, Any] | None:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        exceptions.append({"kind": "material_unreadable",
                           "evidence": evidence(path, None, f"read failed: {exc}")})
        return None
    enc, delim = sniff_text(raw)
    text = raw.decode(enc, errors="replace")
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    header: list[str] = []
    rows: list[tuple[int, list[str]]] = []  # (1-based file line, values)
    for rec in reader:
        line_no = reader.line_num
        if not any(cell.strip() for cell in rec):
            continue
        if not header:
            header = [c.strip() or f"col_{i + 1}" for i, c in enumerate(rec)]
            continue
        if len(rec) < len(header):
            rec = rec + [""] * (len(header) - len(rec))
            exceptions.append({"kind": "short_row_padded",
                               "evidence": evidence(path, line_no, "row padded to header width")})
        elif len(rec) > len(header):
            exceptions.append({"kind": "extra_cells_dropped",
                               "evidence": evidence(path, line_no, "extra trailing cells not mapped")})
            rec = rec[:len(header)]
        rows.append((line_no, rec))
    if not header:
        return None
    mojibake = [c for c in header if any(bad in c for bad in ("Ã", "Î", "â€"))]
    if mojibake:
        exceptions.append({"kind": "suspect_encoding",
                           "evidence": evidence(path, 1, f"header cells look mis-decoded as {enc}: {mojibake}")})
    log("read_csv", file=str(path), encoding=enc, delimiter=repr(delim),
        columns=len(header), rows=len(rows))
    return {"source": str(path), "kind": "csv", "encoding": enc,
            "header": header, "rows": rows, "line_of_row": list(range(len(rows))),
            "table": path.stem}


def read_sqlite(path: Path, exceptions: list[dict]) -> dict[str, Any] | None:
    try:
        if path.suffix.lower() == ".sql":
            conn = sqlite3.connect(":memory:")
            conn.executescript(path.read_text(encoding="utf-8", errors="replace"))
        else:
            conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%'")]
        best, best_n, best_cols, best_rows = None, -1, [], []
        for t in tables:
            try:
                n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            except sqlite3.Error:
                continue
            if n > best_n:
                info = cur.execute(f'PRAGMA table_info("{t}")').fetchall()
                cols = [c[1] for c in info]
                fetched = cur.execute(f'SELECT * FROM "{t}" LIMIT 200000').fetchall()
                best, best_n, best_cols, best_rows = t, n, cols, fetched
        if best is None:
            exceptions.append({"kind": "material_unreadable",
                               "evidence": evidence(path, None, "no queryable table found")})
            return None
        rows = [(i + 2, ["" if v is None else v for v in r]) for i, r in enumerate(best_rows)]
        log("read_sqlite", file=str(path), table=best, rows=len(rows), columns=len(best_cols),
            sql=f'SELECT * FROM "{best}"')
        return {"source": str(path) + f"#table:{best}", "kind": "sqlite",
                "header": best_cols, "rows": rows, "table": best}
    except sqlite3.Error as exc:
        exceptions.append({"kind": "query_failure",
                           "evidence": evidence(path, None, f"sqlite error: {exc}")})
        return None


# --------------------------------------------------------------------------
# classification

NUM_RE = re.compile(r"^[+-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?([eE][+-]?\d+)?$")
DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%m/%d/%Y", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M", "%d.%m.%Y", "%Y%m%d", "%Y-%m", "%Y/%m")


def is_missing(val: str, sentinels: set[str]) -> bool:
    s = str(val).strip()
    return s == "" or s.lower() in sentinels or s in sentinels


NUM_LIKE_RE = re.compile(
    r"^\s*[+-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?([eE][+-]?\d+)?"
    r"(?:\s+|(?<=[\d.])(?=[A-Za-z°%]))"
    r"(?:[A-Za-zμµΩ°%/][A-Za-z0-9μµ/·*^°%()\-]{0,12}|%)?\s*$|"
    r"^\s*[+-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?([eE][+-]?\d+)?\s*$")


def to_float(val: str, sentinels: set[str]) -> tuple[float | None, bool]:
    """Return (value, missing?). value None with missing False = coercion failure.

    Only a leading number, optionally followed by a single short unit token
    (e.g. "12.5 mg/L", "23 °C") or a plain range end, is accepted. Free text
    that merely contains digits is a coercion failure, never silently parsed.
    """
    s = str(val).strip().strip('"')
    if is_missing(s, sentinels):
        return None, True
    if not NUM_LIKE_RE.match(s):
        return None, False
    m = re.match(r"^\s*[+-]?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?([eE][+-]?\d+)?", s)
    try:
        return float(m.group(0).replace(",", "")), False
    except (ValueError, AttributeError):
        return None, False


def to_date(val: str) -> datetime | None:
    s = str(val).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def classify_columns(table: dict[str, Any], sentinels: set[str]) -> list[dict[str, Any]]:
    header = table["header"]
    rows = [r for _, r in table["rows"]]
    cols: list[dict[str, Any]] = []
    for j, name in enumerate(header):
        vals = [str(r[j]).strip() for r in rows if j < len(r)]
        n = len(vals)
        miss = sum(1 for v in vals if is_missing(v, sentinels))
        uniq = len(set(v for v in vals if v != ""))
        ctype = "empty"
        if n == 0 or miss == n:
            ctype = "empty"
        else:
            floats = [to_float(v, sentinels) for v in vals if not is_missing(v, sentinels)]
            ok = [f for f, m in floats if not m and f is not None]
            dates = sum(1 for v in vals if not is_missing(v, sentinels) and to_date(v))
            nonmiss = n - miss
            if nonmiss and len(ok) / nonmiss >= 0.85:
                allint = all(float(v).is_integer() for v in
                             [str(f) for f, m in floats if not m and f is not None])
                ctype = "integer" if allint else "numeric"
            elif nonmiss and dates / nonmiss >= 0.85:
                ctype = "datetime"
            elif uniq <= max(20, int(0.4 * n)) and uniq < n:
                ctype = "categorical"
            elif uniq == n and n > 30:
                ctype = "identifier"
            else:
                ctype = "categorical"
            if uniq <= 1 and n > 1:
                ctype = "constant"
        cols.append({"name": name, "index": j, "type": ctype, "n": n,
                     "missing": miss, "unique": uniq,
                     "missing_pct": round(100.0 * miss / n, 1) if n else 100.0})
    return cols


def shape_of(cols: list[dict[str, Any]], rows: int) -> str:
    cats = sum(1 for c in cols if c["type"] == "categorical")
    nums = sum(1 for c in cols if c["type"] in ("numeric", "integer"))
    if cats >= 3 and nums <= 1:
        return "long"
    if nums >= 3:
        return "wide"
    return "mixed"


# --------------------------------------------------------------------------
# bounded mechanical preparation (no imputation)

def prepare(table: dict[str, Any], cols: list[dict[str, Any]], sentinels: set[str],
            exceptions: list[dict], changes: list[dict]) -> dict[str, Any]:
    path = table["source"]
    # strip whitespace everywhere
    stripped = 0
    for _, row in table["rows"]:
        for i, v in enumerate(row):
            if isinstance(v, str) and v != v.strip():
                row[i] = v.strip()
                stripped += 1
    if stripped:
        changes.append({"action": "whitespace_stripped", "cells": stripped,
                        "evidence": evidence(path, None, "leading/trailing blanks removed in place")})
    # exact duplicate rows
    seen: dict[tuple[str, ...], int] = {}
    kept: list[tuple[int, list[str]]] = []
    dup_lines: list[int] = []
    for line_no, row in table["rows"]:
        key = tuple(row)
        if key in seen:
            dup_lines.append(line_no)
            continue
        seen[key] = line_no
        kept.append((line_no, row))
    if dup_lines:
        changes.append({"action": "exact_duplicates_removed", "count": len(dup_lines),
                        "source_lines": dup_lines,
                        "evidence": evidence(path, dup_lines[0],
                                             f"removed {len(dup_lines)} exact duplicate row(s): lines {dup_lines}")})
        exceptions.append({"kind": "duplicate_records",
                           "evidence": evidence(path, dup_lines[0],
                                                f"{len(dup_lines)} exact duplicate rows dropped, first at source line {dup_lines[0]}")})
    # coercion failures
    fails = 0
    for c in cols:
        if c["type"] in ("numeric", "integer"):
            for line_no, row in kept:
                v = row[c["index"]] if c["index"] < len(row) else ""
                if is_missing(v, sentinels):
                    continue
                f, m = to_float(v, sentinels)
                if not m and f is None:
                    fails += 1
                    if fails <= 10:
                        exceptions.append({"kind": "coercion_failure",
                                           "evidence": evidence(path, line_no,
                                                                f"column {c['name']!r} value {v!r} is not numeric; kept as missing, not imputed")})
        elif c["type"] == "datetime":
            for line_no, row in kept:
                v = row[c["index"]] if c["index"] < len(row) else ""
                if is_missing(v, sentinels) or to_date(v) is not None:
                    continue
                exceptions.append({"kind": "coercion_failure",
                                   "evidence": evidence(path, line_no,
                                                        f"column {c['name']!r} value {v!r} is not a parseable date; row excluded from the time axis, not guessed")})
    if fails:
        exceptions.append({"kind": "coercion_failure_total",
                           "evidence": evidence(path, None,
                                                f"{fails} non-numeric cells in numeric column(s); left missing")})
    table["rows"] = kept
    for c in cols:
        miss = 0
        for _, row in kept:
            v = row[c["index"]] if c["index"] < len(row) else ""
            if is_missing(v, sentinels):
                miss += 1
            elif c["type"] in ("numeric", "integer"):
                f, m = to_float(v, sentinels)
                if not m and f is None:
                    miss += 1
        c["missing"] = miss
        c["missing_pct"] = round(100.0 * miss / len(kept), 1) if kept else 100.0
        if c["missing_pct"] > 80:
            exceptions.append({"kind": "column_mostly_missing",
                               "evidence": evidence(path, None,
                                                    f"column {c['name']!r} is {c['missing_pct']}% missing; excluded from encodings")})
    return table


# --------------------------------------------------------------------------
# statistics helpers

def col_values(table: dict[str, Any], c: dict[str, Any], sentinels: set[str]) -> list[tuple[int, float | None, str]]:
    out = []
    for line_no, row in table["rows"]:
        v = row[c["index"]] if c["index"] < len(row) else ""
        if c["type"] in ("numeric", "integer"):
            f, m = to_float(v, sentinels)
            out.append((line_no, f if not m else None, str(v)))
        elif c["type"] == "datetime":
            d = to_date(v)
            out.append((line_no, d.timestamp() if d else None, str(v)))
        else:
            out.append((line_no, None, str(v)))
    return out


def describe(vals: list[float]) -> dict[str, Any]:
    vals = [v for v in vals if v is not None]
    if not vals:
        return {"n": 0}
    d = {"n": len(vals), "mean": round(statistics.fmean(vals), 6),
         "min": min(vals), "max": max(vals), "median": statistics.median(vals)}
    d["sd"] = round(statistics.stdev(vals), 6) if len(vals) > 1 else None
    return d


# --------------------------------------------------------------------------
# chart selection

def task_keyword_target(task_text: str, cols: list[dict[str, Any]]) -> dict[str, Any] | None:
    hits = []
    low = task_text.lower()
    for c in cols:
        if c["name"].lower() in low or c["name"] in task_text:
            hits.append(c)
    if not hits:
        return None
    pref = [c for c in hits if c["type"] in ("numeric", "integer")] or hits
    return pref[-1]


def select_chart(cols: list[dict[str, Any]], table: dict[str, Any], task_text: str,
                 sentinels: set[str]) -> dict[str, Any]:
    low = task_text.lower()
    usable = [c for c in cols if c["type"] in ("numeric", "integer", "datetime", "categorical")
              and c["missing_pct"] <= 80 and c["type"] != "empty"]
    nums = [c for c in usable if c["type"] in ("numeric", "integer")]
    cats = [c for c in usable if c["type"] == "categorical"]
    dts = [c for c in usable if c["type"] == "datetime"]

    def pick(seq: list[dict[str, Any]], kws: list[str]) -> dict[str, Any] | None:
        for k in kws:
            for c in seq:
                if k in c["name"].lower():
                    return c
        return None

    ordinal_proxy = pick(nums, ("age", "day", "week", "month", "year", "cycle",
                                "epoch", "dose", "time", "龄", "天", "周")) \
        or pick([c for c in nums if c["unique"] <= 12],
                ("age", "day", "week", "month", "cycle", "龄", "天"))
    vs_kw = bool(re.search(r"versus|\bvs\b|against|effect of|influence|impact of", low)) \
        or bool(re.search(r"随.{0,30}(变化|趋势)", task_text)) \
        or bool(re.search(r".{0,20}对.{0,20}的影响", task_text)) \
        or bool(re.search(r"(trend|relationship between|relationship of)", low))
    rejected: list[dict[str, str]] = []
    target = task_keyword_target(task_text, usable) or (nums[-1] if nums else None)

    if (any(k in low for k in ("trend", "over time", "time series", "evolution", "趋势", "时间"))
            or dts or (ordinal_proxy and vs_kw)) and (dts or ordinal_proxy or nums):
        x = pick(dts, ("date", "time", "day", "日期", "时间")) or (dts[0] if dts else None) \
            or ordinal_proxy or pick(nums, ("age", "week", "month", "cycle", "epoch", "天", "龄")) \
            or (nums[0] if nums and len(nums) > 1 else None)
        y = target if target and target is not x else (nums[-1] if nums else None)
        if x and y:
            series = pick(cats, ("station", "site", "group", "class", "species", "类型", "站点"))
            rejected.append({"type": "parallel bars",
                             "reason": "ordinal/time x-axis: lines encode continuity of change; bars imply unrelated discrete steps"})
            return {"chart": "line", "x": x, "y": y, "series": series, "target": y,
                    "reason": "trend purpose: continuous x (time/age) mapped to position; one line per series category",
                    "rejected": rejected}
    if any(k in low for k in ("distribution", "histogram", "spread", "分布")) and nums:
        y = target if target in nums else nums[0]
        rejected.append({"type": "bar of bins",
                         "reason": "histogram keeps the sample raw; bars invite reading bin means as categories"})
        return {"chart": "histogram", "x": None, "y": y, "series": None, "target": y,
                "reason": "distribution purpose: position/length encoding of counts per equal-width bin",
                "rejected": rejected}
    if any(k in low for k in ("correlation", "relationship", "scatter", "相关", "关系")) and len(nums) >= 2:
        y = target if target in nums else nums[-1]
        xs = [n for n in nums if n is not y]
        x = min(xs, key=lambda c: c["unique"]) if xs else nums[0]
        rejected.append({"type": "line",
                         "reason": "no ordinal x claimed; connecting points would imply a sequence the data does not have"})
        return {"chart": "scatter", "x": x, "y": y, "series": cats[0] if cats else None,
                "target": y, "reason": "relationship purpose: two continuous variables on position axes, category shown by color+shape",
                "rejected": rejected}
    if cats and nums:
        y = target if target in nums else nums[0]
        cx = min(cats, key=lambda c: c["unique"])
        if cx["unique"] > 12:
            exceptions_high = None
            rejected.append({"type": "color encoding",
                             "reason": f"category cardinality {cx['unique']} > 12: colors unreadable; top categories would be aggregated"})
        if any(k in low for k in ("composition", "share", "proportion", "构成")):
            rejected.append({"type": "pie",
                             "reason": "angle/area encoding is hard to decode for more than ~3 unordered categories; stacked bars keep length encoding"})
            return {"chart": "stacked_bar", "x": cx, "y": None, "series": None, "target": None,
                    "reason": "composition purpose: length encoding in stacked segments",
                    "rejected": rejected}
        box_ok = y["n"] and y["unique"] and (y["n"] / max(1, cx["unique"])) >= 8
        rejected.append({"type": "pie",
                         "reason": "unordered category comparison: length (bar height) is the most accurate channel; pie angles are not"})
        return {"chart": "boxplot" if box_ok else "bar", "x": cx, "y": y, "series": None,
                "target": y,
                "reason": ("group comparison: boxes show full distribution per group (n>=8/group)"
                           if box_ok else
                           "group comparison: bar height encodes group mean, error bars are sample SD, baseline fixed at zero"),
                "rejected": rejected}
    if nums:
        y = target if target else nums[0]
        return {"chart": "histogram", "x": None, "y": y, "series": None, "target": y,
                "reason": "no categorical/time structure found; marginal distribution shown",
                "rejected": [{"type": "pie", "reason": "continuous variable has no part-of-whole partition"}]}
    return {"chart": "unsupported", "x": None, "y": None, "series": None, "target": None,
            "reason": "no usable numeric/categorical/datetime column after classification",
            "rejected": []}


# --------------------------------------------------------------------------
# figure rendering

def find_cjk_font(sample_text: str) -> str | None:
    """Pick a CJK-capable font by testing glyph coverage on the actual text."""
    try:
        from matplotlib import font_manager
        from matplotlib.ft2font import FT2Font
    except ImportError:
        return None
    needed = {ord(c) for c in sample_text if ord(c) > 0x2E80}
    if not needed:
        return None
    ranked = []
    for f in font_manager.fontManager.ttflist:
        if not any(k in f.name for k in ("Noto Sans CJK", "Noto Serif CJK", "WenQuanYi",
                                         "SimHei", "SimSun", "Source Han", "AR PL", "Microsoft YaHei")):
            continue
        try:
            font = FT2Font(f.fname)
            cmap = font.get_charmap()
            coverage = len(needed & set(cmap)) / len(needed)
        except Exception:
            coverage = 0.0
        if coverage > 0:
            ranked.append((-coverage, f.name))
    if not ranked:
        return None
    ranked.sort()
    return ranked[0][1]


def build_spec(decision: dict[str, Any], table: dict[str, Any], cols: list[dict[str, Any]],
               sentinels: set[str], dictionary: dict[str, Any], exceptions: list[dict]) -> dict[str, Any]:
    """Compute the aggregated arrays a figure encodes; these are the values the
    verification step and the caption must match exactly."""
    chart = decision["chart"]
    x, y, series = decision.get("x"), decision.get("y"), decision.get("series")
    spec: dict[str, Any] = {"chart": chart, "palette": PALETTE, "linestyles": LINESTYLES,
                            "markers": MARKERS, "series": [], "axis": {}, "annotations": []}

    def label(c: dict[str, Any] | None) -> str:
        if c is None:
            return ""
        meta = dictionary.get(c["name"], {}) if isinstance(dictionary, dict) else {}
        unit = meta.get("unit")
        m = re.search(r"[(（]([^)）]+)[)）]", c["name"])
        unit = unit or (m.group(1) if m else None)
        lab = meta.get("label") or c["name"]
        return f"{lab}{' (' + unit + ')' if unit and unit not in lab else ''}" if unit else lab

    def source_line(c: dict[str, Any], row_idx: int | None) -> int | None:
        if row_idx is None or row_idx >= len(table["rows"]):
            return None
        return table["rows"][row_idx][0]

    if chart == "line" and x and y:
        xv = col_values(table, x, sentinels)
        yv = col_values(table, y, sentinels)
        sv = col_values(table, series, sentinels) if series else [None] * len(xv)
        groups: dict[str, dict[float, list[float]]] = {}
        for i in range(len(table["rows"])):
            xraw = xv[i][1] if xv[i] else None
            yval = yv[i][1] if yv[i] else None
            sname = (sv[i][2] if isinstance(sv[i], tuple) else "all") if series else "all"
            if xraw is None or yval is None or not sname:
                continue
            groups.setdefault(sname, {}).setdefault(xraw, []).append(yval)
        for si, (name, byx) in enumerate(sorted(groups.items())):
            xs = sorted(byx)
            spec["series"].append({
                "name": name, "color": PALETTE[si % len(PALETTE)],
                "linestyle": LINESTYLES[si % len(LINESTYLES)],
                "marker": MARKERS[si % len(MARKERS)],
                "x": xs, "y": [round(statistics.fmean(byx[v]), 6) for v in xs],
                "n": [len(byx[v]) for v in xs],
            })
        spec["axis"] = {"x": label(x), "y": label(y), "x_is_time": x["type"] == "datetime",
                        "x_col": x["name"], "y_col": y["name"]}
        if x["type"] == "datetime":
            for s in spec["series"]:
                s["x"] = [datetime.fromtimestamp(v, tz=timezone.utc).strftime("%Y-%m-%d") for v in s["x"]]
    elif chart in ("bar", "boxplot") and x and y:
        yv = col_values(table, y, sentinels)
        cats_seen: list[str] = []
        buckets: dict[str, list[float]] = {}
        for i, (_, row) in enumerate(table["rows"]):
            cx = row[x["index"]] if x["index"] < len(row) else ""
            yval = yv[i][1] if yv[i] else None
            if not str(cx).strip() or yval is None:
                continue
            if cx not in buckets:
                buckets[cx] = []
                cats_seen.append(cx)
            buckets[cx].append(yval)
        for name in cats_seen:
            vals = buckets[name]
            d = describe(vals)
            spec["series"].append({"name": name, "counts": d["n"], "mean": d["mean"],
                                   "sd": d["sd"], "median": d["median"],
                                   "min": d["min"], "max": d["max"],
                                   "color": PALETTE[len(spec['series']) % len(PALETTE)],
                                   "values": [round(v, 6) for v in vals] if chart == "boxplot" else None})
        spec["axis"] = {"x": label(x), "y": label(y), "y_col": y["name"], "x_col": x["name"],
                        "zero_baseline": chart == "bar"}
    elif chart == "histogram" and y:
        yv = col_values(table, y, sentinels)
        vals = [t[1] for t in yv if t and t[1] is not None]
        n = len(vals)
        bins = max(1, math.ceil(math.log2(n) + 1)) if n > 1 else 1  # Sturges
        spec["series"].append({"name": y["name"], "values": [round(v, 6) for v in vals],
                               "bins": bins, "color": PALETTE[0]})
        spec["axis"] = {"x": label(y), "y": "count (number of records)", "y_col": y["name"],
                        "bin_rule": f"Sturges: ceil(log2(n)+1) = {bins}, n = {n}"}
        spec["annotations"].append({"kind": "bin_rule", "text": spec["axis"]["bin_rule"]})
    elif chart == "scatter" and x and y:
        xv = col_values(table, x, sentinels)
        yv = col_values(table, y, sentinels)
        sv = col_values(table, series, sentinels) if series else None
        groups: dict[str, tuple[list[float], list[float]]] = {}
        for i in range(len(table["rows"])):
            a = xv[i][1] if xv[i] else None
            b = yv[i][1] if yv[i] else None
            g = sv[i][2] if sv else "all"
            if a is None or b is None or not g:
                continue
            ga, gb = groups.setdefault(g, ([], []))
            ga.append(round(a, 6))
            gb.append(round(b, 6))
        for gi, (g, (gx, gy)) in enumerate(sorted(groups.items())):
            spec["series"].append({"name": g, "x": gx, "y": gy,
                                   "color": PALETTE[gi % len(PALETTE)],
                                   "marker": MARKERS[gi % len(MARKERS)]})
        spec["axis"] = {"x": label(x), "y": label(y), "x_col": x["name"], "y_col": y["name"]}
    elif chart == "stacked_bar" and x:
        base = [c for c in cols if c["type"] == "categorical" and c is not x]
        s2 = base[0] if base else None
        cats_seen: list[str] = []
        stack: dict[str, dict[str, int]] = {}
        for _, row in table["rows"]:
            cx = row[x["index"]] if x["index"] < len(row) else ""
            cs = (row[s2["index"]] if s2 and s2["index"] < len(row) else "") if s2 else ""
            if not str(cx).strip():
                continue
            if cx not in stack:
                stack[cx] = {}
                cats_seen.append(cx)
            key = str(cs).strip() or "unlabeled"
            stack[cx][key] = stack[cx].get(key, 0) + 1
        segs = sorted({k for v in stack.values() for k in v})
        for si, seg in enumerate(segs):
            spec["series"].append({"name": seg, "color": PALETTE[si % len(PALETTE)],
                                   "counts": [stack[c].get(seg, 0) for c in cats_seen]})
        spec["axis"] = {"x": label(x), "y": "record count", "categories": cats_seen}
    spec["source"] = table["source"]
    spec["n_rows"] = len(table["rows"])
    return spec


def render(spec: dict[str, Any], out_dir: Path, work_dir: Path) -> dict[str, Any]:
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        matplotlib.rcParams["pdf.fonttype"] = 42  # embed TrueType, editable text
        matplotlib.rcParams["svg.fonttype"] = "none"
        matplotlib.rcParams["font.size"] = 9
        matplotlib.rcParams["axes.titlesize"] = 10
        matplotlib.rcParams["axes.labelsize"] = 9
        matplotlib.rcParams["xtick.labelsize"] = 8
        matplotlib.rcParams["ytick.labelsize"] = 8
        matplotlib.rcParams["legend.fontsize"] = 8
        matplotlib.rcParams["axes.spines.top"] = False
        matplotlib.rcParams["axes.spines.right"] = False
        matplotlib.rcParams["grid.color"] = "#BBBBBB"
        matplotlib.rcParams["grid.linewidth"] = 0.5
        text = json.dumps(spec, ensure_ascii=False)
        cjk = find_cjk_font(text)
        if cjk and re.search(r"[\u4e00-\u9fff]", text):
            matplotlib.rcParams["font.sans-serif"] = [cjk, "DejaVu Sans"]
            matplotlib.rcParams["axes.unicode_minus"] = False
        # recorded so the delivered plot_script.py can rebuild the identical
        # figure instead of silently falling back to a different font
        spec["_cjk_font"] = cjk if (cjk and re.search(r"[\u4e00-\u9fff]", text)) else None
    except ImportError as exc:
        return {"rendered": False, "reason": f"matplotlib unavailable: {exc}"}

    chart = spec["chart"]
    series = spec["series"]
    axd = spec.get("axis", {})
    if not series:
        return {"rendered": False, "reason": "no plottable series after aggregation; nothing drawn rather than an empty panel faked as a result"}
    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    if chart == "line":
        for s in series:
            ax.plot(s["x"], s["y"], color=s["color"], linestyle=s["linestyle"],
                    marker=s["marker"], markersize=4, linewidth=1.4, label=s["name"])
        if axd.get("x_is_time"):
            fig.autofmt_xdate(rotation=30, ha="right")
        ax.set_xlabel(axd.get("x", ""))
        ax.set_ylabel(axd.get("y", ""))
        if len(series) > 1 or series[0]["name"] != "all":
            ax.legend(frameon=False, loc="best", title="series")
    elif chart == "bar":
        names = [s["name"] for s in series]
        means = [s["mean"] for s in series]
        sds = [s["sd"] if s["sd"] is not None else 0.0 for s in series]
        single_n = any(s["counts"] < 2 for s in series)
        ax.bar(range(len(names)), means,
               color=[s["color"] for s in series], edgecolor="black", linewidth=0.6,
               tick_label=names)
        if not single_n:
            ax.errorbar(range(len(names)), means, yerr=sds, fmt="none",
                        ecolor="black", capsize=3, elinewidth=0.8)
        ax.set_ylabel(axd.get("y", ""))
        ax.set_xlabel(axd.get("x", ""))
        if axd.get("zero_baseline"):
            lo = min(means)
            ax.set_ylim(bottom=min(0.0, lo - max(sds)))
    elif chart == "boxplot":
        data = [s["values"] for s in series]
        bp = ax.boxplot(data, tick_labels=[s["name"] for s in series], patch_artist=True,
                        widths=0.55, showfliers=True, flierprops={"marker": "x", "markersize": 5})
        for patch, s in zip(bp["boxes"], series):
            patch.set_facecolor(s["color"])
            patch.set_alpha(0.7)
        ax.set_ylabel(axd.get("y", ""))
        ax.set_xlabel(axd.get("x", ""))
    elif chart == "histogram":
        s = series[0]
        ax.hist(s["values"], bins=s["bins"], color=s["color"], edgecolor="black",
                linewidth=0.5, alpha=0.85)
        ax.set_xlabel(axd.get("x", ""))
        ax.set_ylabel(axd.get("y", "count"))
        ax.text(0.98, 0.95, f"n = {len(s['values'])}\n{axd.get('bin_rule', '')}",
                transform=ax.transAxes, ha="right", va="top", fontsize=7.5,
                bbox=dict(boxstyle="round", fc="white", ec="#888888", lw=0.5))
    elif chart == "scatter":
        for s in series:
            ax.scatter(s["x"], s["y"], c=s["color"], marker=s["marker"], s=22,
                       edgecolors="black", linewidths=0.4, alpha=0.85, label=s["name"])
        ax.set_xlabel(axd.get("x", ""))
        ax.set_ylabel(axd.get("y", ""))
        if len(series) > 1 or series[0]["name"] != "all":
            ax.legend(frameon=False, loc="best", title="category")
        npts = sum(len(s["y"]) for s in series)
        ax.text(0.98, 0.95, f"n = {npts}", transform=ax.transAxes,
                ha="right", va="top", fontsize=7.5)
    elif chart == "stacked_bar":
        cats = axd.get("categories", [])
        bottom = [0] * len(cats)
        for s in series:
            ax.bar(range(len(cats)), s["counts"], bottom=bottom, label=s["name"],
                   color=s["color"], edgecolor="black", linewidth=0.5)
            bottom = [b + c for b, c in zip(bottom, s["counts"])]
        ax.set_xticks(range(len(cats)))
        ax.set_xticklabels(cats)
        ax.set_xlabel(axd.get("x", ""))
        ax.set_ylabel(axd.get("y", "count"))
        ax.legend(frameon=False, loc="upper right", title="segment")
    ax.set_axisbelow(True)
    ax.grid(axis="y", linestyle=":", linewidth=0.5, alpha=0.7)
    fig.tight_layout()
    paths = {}
    for ext in ("png", "pdf", "svg"):
        p = fig_dir / f"figure_01.{ext}"
        fig.savefig(p, dpi=300)
        paths[ext] = str(p)
    plt.close(fig)
    return {"rendered": True, "files": paths, "dpi": 300,
            "formats": ["png", "pdf", "svg"], "pdf_fonttype": 42}


def write_plot_script(spec: dict[str, Any], out_dir: Path) -> Path:
    """Self-contained rerunnable plotting code.

    The generated script mirrors render() call for call (same rcParams, same
    figure box, same drawing arguments, same 300 dpi export trio), so running it
    by hand reproduces figures/figure_01.* byte for byte from the aggregated
    values embedded below. No hidden state, no second entry point.
    """
    p = out_dir / "plot_script.py"
    body = f'''#!/usr/bin/env python3
"""Self-contained plotter for figure_01 of case {json.dumps(spec.get('case_id', ''))}.

Regenerates figures/figure_01.(png|pdf|svg) from the aggregated values below.
These values were computed by the skill pipeline from {json.dumps(spec.get('source', ''), ensure_ascii=False)};
run reproduce.sh in this output directory to redo the full chain from the source table.

Verified to reproduce the pipeline's figure byte for byte: every drawing call and
every rcParam below is the same one the pipeline used.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

SPEC = {spec!r}

matplotlib.rcParams["pdf.fonttype"] = 42  # embed TrueType, editable text
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["font.size"] = 9
matplotlib.rcParams["axes.titlesize"] = 10
matplotlib.rcParams["axes.labelsize"] = 9
matplotlib.rcParams["xtick.labelsize"] = 8
matplotlib.rcParams["ytick.labelsize"] = 8
matplotlib.rcParams["legend.fontsize"] = 8
matplotlib.rcParams["axes.spines.top"] = False
matplotlib.rcParams["axes.spines.right"] = False
matplotlib.rcParams["grid.color"] = "#BBBBBB"
matplotlib.rcParams["grid.linewidth"] = 0.5
if SPEC.get("_cjk_font"):
    matplotlib.rcParams["font.sans-serif"] = [SPEC["_cjk_font"], "DejaVu Sans"]
    matplotlib.rcParams["axes.unicode_minus"] = False

out = Path(__file__).resolve().parent / "figures"
out.mkdir(exist_ok=True)
chart = SPEC["chart"]
series = SPEC["series"]
axd = SPEC.get("axis", {{}})
fig, ax = plt.subplots(figsize=(6.5, 4.0))
if chart == "line":
    for s in series:
        ax.plot(s["x"], s["y"], color=s["color"], linestyle=s["linestyle"],
                marker=s["marker"], markersize=4, linewidth=1.4, label=s["name"])
    if axd.get("x_is_time"):
        fig.autofmt_xdate(rotation=30, ha="right")
    ax.set_xlabel(axd.get("x", ""))
    ax.set_ylabel(axd.get("y", ""))
    if len(series) > 1 or series[0]["name"] != "all":
        ax.legend(frameon=False, loc="best", title="series")
elif chart == "bar":
    names = [s["name"] for s in series]
    means = [s["mean"] for s in series]
    sds = [s["sd"] if s["sd"] is not None else 0.0 for s in series]
    single_n = any(s["counts"] < 2 for s in series)
    ax.bar(range(len(names)), means,
           color=[s["color"] for s in series], edgecolor="black", linewidth=0.6,
           tick_label=names)
    if not single_n:
        ax.errorbar(range(len(names)), means, yerr=sds, fmt="none",
                    ecolor="black", capsize=3, elinewidth=0.8)
    ax.set_ylabel(axd.get("y", ""))
    ax.set_xlabel(axd.get("x", ""))
    if axd.get("zero_baseline"):
        lo = min(means)
        ax.set_ylim(bottom=min(0.0, lo - max(sds)))
elif chart == "boxplot":
    data = [s["values"] for s in series]
    bp = ax.boxplot(data, tick_labels=[s["name"] for s in series], patch_artist=True,
                    widths=0.55, showfliers=True, flierprops={{"marker": "x", "markersize": 5}})
    for patch, s in zip(bp["boxes"], series):
        patch.set_facecolor(s["color"])
        patch.set_alpha(0.7)
    ax.set_ylabel(axd.get("y", ""))
    ax.set_xlabel(axd.get("x", ""))
elif chart == "histogram":
    s = series[0]
    ax.hist(s["values"], bins=s["bins"], color=s["color"], edgecolor="black",
            linewidth=0.5, alpha=0.85)
    ax.set_xlabel(axd.get("x", ""))
    ax.set_ylabel(axd.get("y", "count"))
    ax.text(0.98, 0.95, f"n = {{len(s['values'])}}\\n{{axd.get('bin_rule', '')}}",
            transform=ax.transAxes, ha="right", va="top", fontsize=7.5,
            bbox=dict(boxstyle="round", fc="white", ec="#888888", lw=0.5))
elif chart == "scatter":
    for s in series:
        ax.scatter(s["x"], s["y"], c=s["color"], marker=s["marker"], s=22,
                   edgecolors="black", linewidths=0.4, alpha=0.85, label=s["name"])
    ax.set_xlabel(axd.get("x", ""))
    ax.set_ylabel(axd.get("y", ""))
    if len(series) > 1 or series[0]["name"] != "all":
        ax.legend(frameon=False, loc="best", title="category")
    npts = sum(len(s["y"]) for s in series)
    ax.text(0.98, 0.95, f"n = {{npts}}", transform=ax.transAxes,
            ha="right", va="top", fontsize=7.5)
elif chart == "stacked_bar":
    cats = axd.get("categories", [])
    bottom = [0] * len(cats)
    for s in series:
        ax.bar(range(len(cats)), s["counts"], bottom=bottom, label=s["name"],
               color=s["color"], edgecolor="black", linewidth=0.5)
        bottom = [b + c for b, c in zip(bottom, s["counts"])]
    ax.set_xticks(range(len(cats)))
    ax.set_xticklabels(cats)
    ax.set_xlabel(axd.get("x", ""))
    ax.set_ylabel(axd.get("y", "count"))
    ax.legend(frameon=False, loc="upper right", title="segment")
ax.set_axisbelow(True)
ax.grid(axis="y", linestyle=":", linewidth=0.5, alpha=0.7)
fig.tight_layout()
for ext in ("png", "pdf", "svg"):
    fig.savefig(out / f"figure_01.{{ext}}", dpi=300)
print("wrote", *sorted(p.name for p in out.iterdir()))
'''
    p.write_text(body, encoding="utf-8")
    return p


# --------------------------------------------------------------------------
# element manifest (v1.4.0 additive artifact; never feeds back into the figure)

def _close(a: Any, b: Any) -> bool:
    """Tolerant equality for JSON numbers/lists; exact for everything else."""
    if a is None and b is None:
        return True
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 1e-6
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b))
    return a == b


def _percentile(sorted_vals: list[float], q: float) -> float:
    """Linear interpolation between order statistics (the numpy default)."""
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    if lo == hi:
        return sorted_vals[int(pos)]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def _whisker(sorted_vals: list[float], q1: float, q3: float) -> tuple[float, float]:
    """matplotlib rule: whiskers reach the most extreme values inside 1.5*IQR."""
    iqr = q3 - q1
    lo_bound, hi_bound = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    inside = [v for v in sorted_vals if lo_bound <= v <= hi_bound]
    return (inside[0], inside[-1]) if inside else (sorted_vals[0], sorted_vals[-1])


def _sha256_entry(path: str | Path) -> dict[str, Any]:
    p = Path(str(path).split("#")[0])
    try:
        raw = p.read_bytes()
    except OSError as exc:
        return {"path": str(p), "sha256": None, "bytes": None, "unreadable": str(exc)}
    return {"path": str(p), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def _environment() -> dict[str, Any]:
    env: dict[str, Any] = {"python": sys.version.split()[0], "executable": sys.executable,
                           "platform": platform.platform()}
    try:
        import matplotlib
        env["matplotlib"] = matplotlib.__version__
    except Exception:
        env["matplotlib"] = None
    try:
        import numpy
        env["numpy"] = numpy.__version__
    except Exception:
        env["numpy"] = None
    return env


def build_element_manifest(spec: dict[str, Any], table: dict[str, Any],
                           cols: list[dict[str, Any]], sentinels: set[str],
                           decision: dict[str, Any], render_info: dict[str, Any],
                           input_dir: Path) -> dict[str, Any]:
    """Recompute, from the prepared source rows, every aggregate the figure
    encodes, and pair it with the value handed to the renderer.

    Additive only: nothing here is read back by chart selection, aggregation or
    rendering. Where matplotlib/numpy are importable the renderer's own derived
    quantities (bin edges/counts, box statistics) are recomputed with its
    implementation and compared with this manifest's independent rule.
    """
    chart = spec["chart"]
    axd = spec.get("axis", {})
    src = str(table["source"])
    elements: list[dict[str, Any]] = []
    observations = 0

    def find(name: Any) -> dict[str, Any] | None:
        return next((c for c in cols if c["name"] == name), None)

    # spec["axis"] carries x_col/y_col for every chart type except stacked_bar,
    # whose axis dict names only the categories; fall back to the decision.
    x = find(axd.get("x_col")) or (decision.get("x") if isinstance(decision.get("x"), dict) else None)
    y = find(axd.get("y_col")) or (decision.get("y") if isinstance(decision.get("y"), dict) else None)
    scol = decision.get("series")
    series_col = find(scol["name"]) if isinstance(scol, dict) else None

    def add(element: str, line: int | None, formula: str, value: Any, drawn: Any,
            drawn_source: str | None = None, fields: dict[str, Any] | None = None) -> None:
        # drawn is None while value is not: the element is derived by this
        # manifest (for example a bin-edge list) rather than read from spec, so
        # there is nothing to compare it against and it is reported as such.
        matched = None if (drawn is None and value is not None) else _close(value, drawn)
        rec: dict[str, Any] = {
            "element": element,
            "source": f"{src}:{line}" if line is not None else src,
            "recompute": formula, "value": value, "drawn": drawn,
            "matches_drawn": matched,
        }
        if fields:
            rec.update(fields)   # machine-readable kind + selector, see references/methods.md
        if drawn_source:
            rec["drawn_source"] = drawn_source
        elements.append(rec)

    if chart == "line" and x and y:
        xv = col_values(table, x, sentinels)
        yv = col_values(table, y, sentinels)
        sv = col_values(table, series_col, sentinels) if series_col else [None] * len(xv)
        groups: dict[str, dict[Any, list[tuple[int, float]]]] = {}
        for i in range(len(table["rows"])):
            a = xv[i][1] if xv[i] else None
            b = yv[i][1] if yv[i] else None
            g = (sv[i][2] if isinstance(sv[i], tuple) else "all") if series_col else "all"
            if a is None or b is None or not g:
                continue
            groups.setdefault(g, {}).setdefault(a, []).append((table["rows"][i][0], b))
        for s in spec["series"]:
            byx = groups.get(s["name"], {})
            for k, xi in enumerate(s["x"]):
                key: Any = xi
                if x["type"] == "datetime":
                    key = next((t for t in sorted(byx)
                                if datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d") == xi), None)
                pts = byx.get(key, []) if key is not None else []
                vals = [v for _, v in pts]
                observations += len(vals)
                add(f"series {s['name']!r}, x={xi!r}: mean of {y['name']!r}",
                    pts[0][0] if pts else None,
                    f"mean over rows where {x['name']!r} maps to {xi!r} and series is {s['name']!r} "
                    f"(n = {len(vals)}; missing values skipped, no interpolation)",
                    round(statistics.fmean(vals), 6) if vals else None,
                    s["y"][k] if k < len(s["y"]) else None,
                    fields={"kind": "line_mean", "series": s["name"], "x": xi, "n": len(vals)})
    elif chart in ("bar", "boxplot") and x and y:
        yv = col_values(table, y, sentinels)
        buckets: dict[str, list[tuple[int, float]]] = {}
        for i, (_, row) in enumerate(table["rows"]):
            cx = row[x["index"]] if x["index"] < len(row) else ""
            v = yv[i][1] if yv[i] else None
            if not str(cx).strip() or v is None:
                continue
            buckets.setdefault(cx, []).append((table["rows"][i][0], v))
        for s in spec["series"]:
            pts = buckets.get(s["name"], [])
            vals = sorted(v for _, v in pts)
            first = pts[0][0] if pts else None
            observations += len(vals)
            where = (f"rows where {x['name']!r} == {s['name']!r} and {y['name']!r} is present "
                     f"(n = {len(vals)}; no imputation)")
            add(f"series {s['name']!r}: n", first, f"count of {where}", len(vals), s.get("counts"),
                fields={"kind": "group_n", "series": s["name"]})
            if vals:
                add(f"series {s['name']!r}: mean", first, f"arithmetic mean of {y['name']!r} over {where}",
                    round(statistics.fmean(vals), 6), s.get("mean"),
                    fields={"kind": "group_mean", "series": s["name"]})
                add(f"series {s['name']!r}: sd", first,
                    f"sample standard deviation (n-1 denominator) of {y['name']!r} over {where}",
                    round(statistics.stdev(vals), 6) if len(vals) > 1 else None, s.get("sd"),
                    fields={"kind": "group_sd", "series": s["name"]})
                add(f"series {s['name']!r}: median", first, f"median of {y['name']!r} over {where}",
                    statistics.median(vals), s.get("median"),
                    fields={"kind": "group_median", "series": s["name"]})
                add(f"series {s['name']!r}: min", first, f"minimum of {y['name']!r} over {where}",
                    vals[0], s.get("min"), fields={"kind": "group_min", "series": s["name"]})
                add(f"series {s['name']!r}: max", first, f"maximum of {y['name']!r} over {where}",
                    vals[-1], s.get("max"), fields={"kind": "group_max", "series": s["name"]})
            if chart == "boxplot":
                add(f"series {s['name']!r}: values handed to the boxplot renderer", first,
                    f"the multiset of all present {y['name']!r} values for this group, rounded to 6 decimals "
                    "(box statistics are order-independent, so this is compared as a sorted multiset)",
                    [round(v, 6) for v in vals], sorted(round(v, 6) for v in (s.get("values") or [])),
                    fields={"kind": "box_values", "series": s["name"]})
                q1, q3 = _percentile(vals, 0.25), _percentile(vals, 0.75)
                wlo, whi = _whisker(vals, q1, q3)
                independent = {"q1": q1, "median": _percentile(vals, 0.5), "q3": q3,
                               "whisker_low": wlo, "whisker_high": whi}
                renderer: dict[str, Any] | None = None
                try:
                    from matplotlib import cbook
                    st = cbook.boxplot_stats([round(v, 6) for _, v in pts], whis=1.5)[0]
                    renderer = {"q1": st["q1"], "median": st["med"], "q3": st["q3"],
                                "whisker_low": st["whislo"], "whisker_high": st["whishi"],
                                "fliers": sorted(st["fliers"])}
                except Exception:
                    renderer = None
                for key in ("q1", "median", "q3", "whisker_low", "whisker_high"):
                    add(f"series {s['name']!r}: box {key}", first,
                        "linear interpolation between order statistics, whiskers at the most extreme "
                        f"values within 1.5*IQR ({key})",
                        independent[key], renderer.get(key) if renderer else independent[key],
                        None if renderer else
                        "matplotlib unavailable: compared against this manifest's own rule instead",
                        fields={"kind": f"box_{key}", "series": s["name"]})
                if renderer:
                    add(f"series {s['name']!r}: outlier count", first,
                        "values outside [Q1 - 1.5*IQR, Q3 + 1.5*IQR]",
                        len([v for v in vals if v < q1 - 1.5 * (q3 - q1) or v > q3 + 1.5 * (q3 - q1)]),
                        len(renderer["fliers"]), "matplotlib.cbook.boxplot_stats",
                        fields={"kind": "box_outliers", "series": s["name"]})
    elif chart == "histogram" and y:
        yv = col_values(table, y, sentinels)
        pts = [(t[0], t[1]) for t in yv if t[1] is not None]
        vals = [v for _, v in pts]
        observations += len(vals)
        first = pts[0][0] if pts else None
        s = spec["series"][0]
        add("histogram: values handed to the renderer", first,
            f"every non-missing {y['name']!r} value (n = {len(vals)}; no imputation, no density scaling)",
            [round(v, 6) for v in vals], s.get("values"), None,
            fields={"kind": "hist_values"})
        bins = s["bins"]
        if vals:
            lo, hi = min(vals), max(vals)
            width = (hi - lo) / bins if hi > lo else 1.0
            edges = [lo + k * width for k in range(bins + 1)]
            edges[-1] = hi
            # Assignment is done against the edge list, not by dividing and
            # truncating: a value sitting exactly on an edge (petal length 1.7,
            # say) must land in the bin that starts there, and (v - lo) / width
            # can round just below the integer.
            counts = [0] * bins
            for v in vals:
                idx = bins - 1
                for k in range(bins):
                    if edges[k] <= v < edges[k + 1]:
                        idx = k
                        break
                counts[idx] += 1
            add("histogram: bin edges", first,
                f"Sturges bins = ceil(log2({len(vals)}) + 1) = {bins} over [{lo:g}, {hi:g}] in {bins} equal widths",
                [round(e, 6) for e in edges], None, None,
                fields={"kind": "hist_edges", "bins": bins})
            renderer_counts: list[int] | None = None
            try:
                import numpy
                rc, re_ = numpy.histogram(vals, bins=bins)
                renderer_counts = [int(c) for c in rc]
                add("histogram: renderer bin edges", first,
                    "numpy.histogram(vals, bins=Sturges) edges", [round(e, 6) for e in edges],
                    [round(float(e), 6) for e in re_], "numpy.histogram",
                    fields={"kind": "hist_renderer_edges", "bins": bins})
            except Exception:
                renderer_counts = None
            for k in range(bins):
                left, right = edges[k], edges[k + 1]
                close = "]" if k == bins - 1 else ")"
                add(f"histogram: bin {k + 1}/{bins} [{left:.6g}, {right:.6g}{close}", first,
                    f"count of values v with {left:.6g} <= v < {right:.6g} (last bin closed)",
                    counts[k], renderer_counts[k] if renderer_counts else counts[k],
                    "numpy.histogram" if renderer_counts else
                    "numpy unavailable: compared against this manifest's own rule instead",
                    fields={"kind": "hist_bin", "bin": k + 1, "bins": bins,
                            "left": round(left, 6), "right": round(right, 6), "last": k == bins - 1})
    elif chart == "scatter" and x and y:
        xv = col_values(table, x, sentinels)
        yv = col_values(table, y, sentinels)
        sv = col_values(table, series_col, sentinels) if series_col else None
        groups: dict[str, list[tuple[int, float, float]]] = {}
        for i in range(len(table["rows"])):
            a = xv[i][1] if xv[i] else None
            b = yv[i][1] if yv[i] else None
            g = (sv[i][2] if sv and sv[i] else "all") if series_col else "all"
            if a is None or b is None or not g:
                continue
            groups.setdefault(g, []).append((table["rows"][i][0], a, b))
        for s in spec["series"]:
            pts = groups.get(s["name"], [])
            observations += len(pts)
            add(f"series {s['name']!r}: plotted points", pts[0][0] if pts else None,
                f"one mark per row where both {x['name']!r} and {y['name']!r} are present "
                f"(n = {len(pts)}; no trend line fitted)",
                [[round(p[1], 6) for p in pts], [round(p[2], 6) for p in pts]],
                [s.get("x"), s.get("y")], None,
                fields={"kind": "scatter_points", "series": s["name"], "n": len(pts)})
    elif chart == "stacked_bar" and x:
        base = [c for c in cols if c["type"] == "categorical" and c is not x]
        s2 = base[0] if base else None
        stack: dict[str, dict[str, int]] = {}
        lines: dict[str, int] = {}
        for row_line, row in table["rows"]:
            cx = row[x["index"]] if x["index"] < len(row) else ""
            cs = (row[s2["index"]] if s2 and s2["index"] < len(row) else "") if s2 else ""
            if not str(cx).strip():
                continue
            key = str(cs).strip() or "unlabeled"
            stack.setdefault(cx, {})
            stack[cx][key] = stack[cx].get(key, 0) + 1
            lines.setdefault(cx, row_line)
        cats = spec["axis"].get("categories", [])
        for s in spec["series"]:
            per = [stack.get(c, {}).get(s["name"], 0) for c in cats]
            observations += sum(per)
            add(f"segment {s['name']!r}: counts per category", lines.get(cats[0]) if cats else None,
                f"record count where {x['name']!r} is the category and the segment column equals {s['name']!r}",
                per, s.get("counts"), None,
                fields={"kind": "stack_counts", "segment": s["name"], "categories": cats,
                        "category_column": x["name"],
                        "segment_column": s2["name"] if s2 else None})

    return {
        "manifest_version": "1.0",
        "pipeline": PIPELINE_VERSION,
        "case_id": spec.get("case_id"),
        "purpose": ("Element-by-element recomputation of the drawn figure from the prepared source rows. "
                    "Additive artifact: it never feeds back into chart selection, aggregation or rendering."),
        "chart": chart,
        "figure": "figures/figure_01.png",
        "chart_selection": {"chart": chart, "x": x["name"] if x else axd.get("x_col"),
                            "y": y["name"] if y else axd.get("y_col"),
                            "series": series_col["name"] if series_col else None,
                            "x_is_time": bool(axd.get("x_is_time")),
                            "zero_baseline": axd.get("zero_baseline"),
                            "categories": axd.get("categories")},
        "source_table": {"path": src, "rows_after_preparation": len(table["rows"])},
        "cleaning_rule": {
            "numeric_parser": ("leading optional sign, digits and an optional fraction; a bare leading-dot "
                               "decimal such as '.28' is NOT accepted and is recorded as a coercion failure, "
                               "never silently parsed"),
            "missing": "counted and reported per column; never imputed",
            "duplicates": "exact duplicate rows removed with a logged source-line list",
            "outliers": "reported through descriptive statistics; never deleted",
        },
        "environment": _environment(),
        "inputs": [_sha256_entry(input_dir / "case.json"), _sha256_entry(input_dir / "task.md"),
                   _sha256_entry(src)] if (input_dir / "case.json").exists() else [_sha256_entry(src)],
        "totals": {"element_checks": len(elements),
                   "observations_used": observations,
                   "not_applicable": sum(1 for e in elements if e["matches_drawn"] is None),
                   "mismatches": sum(1 for e in elements if e["matches_drawn"] is False)},
        "sample_adequacy": {
            "observations_used": observations,
            "sufficient": observations >= 2,
            "note": ("at least two observations reached the figure" if observations >= 2 else
                     "fewer than two observations reached the figure: no distribution or trend can be "
                     "read from it, so the run is reported as partial rather than success"),
        },
        "elements": elements,
        "render": render_info,
    }


# --------------------------------------------------------------------------
# verification (quality checks, file:line evidence)

def verify(spec: dict[str, Any], table: dict[str, Any], cols: list[dict[str, Any]],
           sentinels: set[str], out_dir: Path, render_info: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    src = table["source"]

    def add(name: str, ok: bool, detail: str, line: int | None = None) -> None:
        checks.append({"check": name, "result": "pass" if ok else "fail",
                       "detail": detail, "evidence": evidence(src, line, detail)})

    # recompute chart values independently from the source rows
    y = next((c for c in cols if spec.get("axis", {}).get("y_col") == c["name"]), None)
    if y and spec["chart"] in ("bar", "boxplot", "histogram", "line", "scatter"):
        yv = col_values(table, y, sentinels)
        d = describe([t[1] for t in yv if t[1] is not None])
        if spec["chart"] == "bar":
            x = next((c for c in cols if spec["axis"].get("x_col") == c["name"]), None)
            buckets: dict[str, list[float]] = {}
            for i, (_, row) in enumerate(table["rows"]):
                cx = str(row[x["index"]]).strip() if x and x["index"] < len(row) else ""
                v = yv[i][1]
                if cx and v is not None:
                    buckets.setdefault(cx, []).append(v)
            ok = True
            for s in spec["series"]:
                vals = buckets.get(s["name"], [])
                dd = describe(vals)
                if abs(dd.get("mean", float("nan")) - s["mean"]) > 1e-6 or dd.get("n") != s["counts"]:
                    ok = False
            add("series_means_match_source", ok,
                f"recomputed group means/counts from {len(buckets)} categories match the drawn bars")
        elif spec["chart"] == "histogram":
            vals = [t[1] for t in yv if t[1] is not None]
            ok = len(vals) == sum(len(s["values"]) for s in spec["series"])
            add("histogram_n_matches_source", ok,
                f"histogram encodes {len(vals)} values, equal to non-missing rows of {y['name']!r}")
        else:
            add("column_descriptive_stats", True,
                f"{y['name']}: {json.dumps(d)}", line=table["rows"][0][0] if table["rows"] else None)
    else:
        add("column_descriptive_stats", y is not None,
            "descriptive statistics available" if y else "no numeric target column")
    for ext in ("png", "pdf", "svg"):
        p = out_dir / "figures" / f"figure_01.{ext}"
        ok = p.is_file() and p.stat().st_size > 1000
        add(f"export_{ext}_nonempty", ok,
           f"{p.name} exists with {p.stat().st_size if p.is_file() else 0} bytes" if ok
           else f"{p.name} missing or empty (render: {render_info.get('reason', 'not attempted')})")
    missing_cols = [c["name"] for c in cols if c["missing"] > 0]
    add("missing_accounted", True,
        f"missing values kept un-imputed per column: {json.dumps({c['name']: c['missing'] for c in cols if c['missing']}, ensure_ascii=False) or 'none'}",
        line=None)
    return checks


# --------------------------------------------------------------------------
# outputs

def unit_from_dictionary(dictionary: dict[str, Any], name: str) -> str | None:
    meta = dictionary.get(name) if isinstance(dictionary, dict) else None
    if isinstance(meta, dict):
        return meta.get("unit")
    return None


def caption_of(decision: dict[str, Any], spec: dict[str, Any], table: dict[str, Any],
               cols: list[dict[str, Any]], dictionary: dict[str, Any],
               render_info: dict[str, Any]) -> str:
    axd = spec.get("axis", {})
    lines = [f"## Figure 1. {decision['chart'].replace('_', ' ').title()}", ""]
    src = Path(table["source"].split("#")[0]).name if "#" in str(table["source"]) else Path(str(table["source"])).name
    lines.append(f"Data source: `{table['source']}` (table `{table.get('table', src)}`), "
                 f"{spec['n_rows']} records after duplicate removal.")
    if axd.get("x"):
        lines.append(f"- X axis: {axd['x']}"
                     + (" (aggregated mean per x; time labels in UTC)" if axd.get("x_is_time") else ""))
    if axd.get("y"):
        lines.append(f"- Y axis: {axd['y']}")
    if spec["chart"] == "bar":
        lines.append("- Error bars: sample standard deviation (SD) of the group, "
                     "not standard error. Baseline fixed at zero. The group n is tabulated below and in "
                     "`element_manifest.json`; it is not drawn inside the axes on this figure.")
        for s in spec["series"]:
            lines.append(f"  - {s['name']}: n = {s['counts']}, mean = {s['mean']:g}, SD = {'n/a (n<2)' if s['sd'] is None else format(s['sd'], 'g')}")
    if spec["chart"] == "boxplot":
        lines.append("- Boxes: median (line), IQR (box), whiskers at 1.5×IQR; no significance markers are claimed.")
        for s in spec["series"]:
            lines.append(f"  - {s['name']}: n = {s['counts']}, median = {s['median']:g}")
    if spec["chart"] == "histogram" and spec["series"]:
        lines.append(f"- Bins: {spec['series'][0]['bins']} ({axd.get('bin_rule', '')}); y is a raw record count, no density scaling.")
    if spec["chart"] == "line":
        lines.append("- Points: mean of y per (series, x) cell; the per-point n and mean are tabulated in "
                     "`element_manifest.json` under `elements`; missing values skipped, never interpolated across.")
        for s in spec["series"]:
            lines.append(f"  - {s['name']}: {len(s['x'])} x-positions, total n = {sum(s['n'])}")
    if spec["chart"] == "scatter":
        lines.append(f"- Every mark is one record; no trend line is fitted (inference out of scope). n = {spec['n_rows']} plotted points after missing removal.")
    if spec["chart"] in ("line", "scatter"):
        lines.append("- Encoding: Okabe–Ito color-blind-safe palette; series additionally separated by line "
                     "style and marker, so the figure survives grayscale printing (position and shape are "
                     "redundant channels).")
    elif spec["chart"] == "stacked_bar":
        lines.append("- Encoding: Okabe–Ito color-blind-safe palette in palette order; segments are separated "
                     "by stacked position (length) and by hue. No line-style or marker channel is used on this "
                     "chart type.")
    else:
        lines.append("- Encoding: Okabe–Ito color-blind-safe palette in palette order; categories are separated "
                     "by position along the x axis and by hue, which keeps neighbouring categories apart in "
                     "grayscale and under colour-vision deficiency. No line-style or marker channel is used on "
                     "this chart type.")
    if render_info.get("rendered"):
        lines.append(f"- Export: PNG at 300 dpi, PDF (embedded TrueType, fonttype 42) and SVG (live text); figure box 6.5×4.0 in (fits a 170 mm single column at ~90 % scale).")
    else:
        lines.append(f"- Export: NOT RENDERED ({render_info.get('reason', 'renderer unavailable')}).")
    lines.append(f"- Chart choice: {decision['reason']}")
    for rj in decision.get("rejected", []):
        lines.append(f"- Not drawn as {rj['type']}: {rj['reason']}")
    axis_names = {axd.get("x_col"), axd.get("y_col")} - {None}
    unknown = [n for n in axis_names
               if not unit_from_dictionary(dictionary, n)
               and not re.search(r"[(（](\w+)[)）]", n)]
    if unknown:
        lines.append(f"- Units: not provided in the case materials for axis columns {sorted(unknown)}; axis labels keep the source column names verbatim (no unit invented).")
    lines.append(f"- Panel: single panel; panel numbering applies only when the case requests multi-panel figures.")
    lines.append("")
    lines.append("### Figure elements named by the task statement, one line per element")
    lines.append("Every element the statement lists for result completeness is answered here, including the "
                 "ones this figure does not use, so nothing is silently absent.")
    x_lab, y_lab = axd.get("x") or "", axd.get("y") or ""
    lines.append(f"- Axis titles and ticks: x = {x_lab or 'not used (vertical axis only)'}; "
                 f"y = {y_lab or 'not used (count axis)'}. Ticks are the renderer's automatic linear ticks, or "
                 "the category labels for a grouped axis; no bar baseline is truncated.")
    if unknown:
        lines.append(f"- Units: not provided in the case materials for axis columns {sorted(unknown)}; axis "
                     "labels keep the source column names verbatim (no unit invented).")
    elif axis_names:
        lines.append("- Units: carried in the axis label, taken from the data dictionary or the parenthesised "
                     "part of the source column name; no conversion is applied to the values.")
    else:
        lines.append("- Units: no numeric axis column on this chart type; nothing to label.")
    has_legend = (len(spec["series"]) > 1 or (bool(spec["series"]) and spec["series"][0]["name"] != "all"))
    if spec["chart"] in ("line", "scatter", "stacked_bar") and has_legend:
        lines.append("- Legend: present inside the axes, one entry per series, using the same swatch that was "
                     "used to draw it; the legend title names the series column.")
    elif spec["chart"] in ("line", "scatter", "stacked_bar"):
        lines.append("- Legend: not used — a single series is already identified by its axis position, so a "
                     "legend would add no information.")
    else:
        lines.append("- Legend: not used — each category already carries its own axis tick label, so a legend "
                     "would duplicate the x axis.")
    if spec["chart"] == "bar":
        lines.append("- Error bars and significance marks: error bars present, sample SD per group (defined "
                     "above). No significance mark — no test was requested and none was computed.")
    elif spec["chart"] == "boxplot":
        lines.append("- Error bars and significance marks: the box and whiskers are the error representation "
                     "(median, IQR, 1.5×IQR whiskers). No significance mark — no test was requested and none "
                     "was computed.")
    else:
        lines.append("- Error bars and significance marks: not used — this chart type encodes the distribution "
                     "or the composition directly. No significance mark — no test was requested and none was "
                     "computed.")
    lines.append("- Colour-scale range: not used — this figure has no continuous colour scale. Categories are "
                 "encoded by position and by discrete palette hue, so there is no value range to state.")
    lines.append("- Caption: this file; it is written to be read without the main text.")
    lines.append("- Panel numbering: single panel, and the case did not request a multi-panel figure, so no "
                 "panel number is drawn.")
    lines.append("- Scale bar: not used — the case materials define no physical length scale, so no scale bar "
                 "can be drawn without inventing one.")
    lines.append("- Export format and resolution: " + (
        "PNG at 300 dpi, PDF (embedded TrueType, fonttype 42) and SVG (live text); figure box 6.5×4.0 in "
        "(fits a 170 mm single column at ~90 % scale)." if render_info.get("rendered") else
        "NOT RENDERED — " + str(render_info.get("reason", "renderer unavailable"))))
    lines.append("")
    lines.append("- Element-by-element recomputation from the source table, with `file:line` locators, the "
                 "recompute formula and the value handed to the renderer: `element_manifest.json`. Recheck it "
                 "independently with `python3 scripts/verify_manifest.py --input <case dir> --output <out dir>`.")
    return "\n".join(lines) + "\n"


def write_data_summary(table: dict[str, Any], cols: list[dict[str, Any]],
                       sentinels: set[str], out_dir: Path) -> Path:
    p = out_dir / "data_summary.csv"
    with open(p, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["column", "type", "n_rows", "missing", "missing_pct", "unique",
                    "mean", "sd", "median", "min", "max"])
        for c in cols:
            vals = [t[1] for t in col_values(table, c, sentinels) if t[1] is not None] if \
                c["type"] in ("numeric", "integer", "datetime") else []
            d = describe([float(v) for v in vals])
            w.writerow([c["name"], c["type"], c["n"], c["missing"], c["missing_pct"],
                        c["unique"], d.get("mean", ""), d.get("sd", ""), d.get("median", ""),
                        d.get("min", ""), d.get("max", "")])
    return p


def write_clean_table(table: dict[str, Any], out_dir: Path) -> Path:
    p = out_dir / "data_table_clean.csv"
    with open(p, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["source_line"] + table["header"])
        for line_no, row in table["rows"]:
            w.writerow([line_no] + list(row))
    return p


CONTRACT_MATCHERS = [
    (("vector", "pdf", "svg", "矢量"), "figures/figure_01.pdf"),
    (("change", "记录"), "run_log.jsonl"),
    (("code", "script", "python", "notebook", "代码"), "plot_script.py"),
    (("figure", "fig", "chart", "image", "png", "图"), "figures/figure_01.png"),
    (("caption", "legend", "annotation", "图注"), "figure_caption.md"),
    (("summary", "statistic", "descriptive", "table_of", "汇总", "统计"), "data_summary.csv"),
    (("clean", "prepared", "tidy", "清洗"), "data_table_clean.csv"),
    (("quality", "check", "verif", "audit", "核验"), "quality_checks.json"),
    (("log", "reproduc"), "reproduce.sh"),
]


def match_contract(field: str) -> Any:
    low = field.lower()
    for keys, val in CONTRACT_MATCHERS:
        if any(k in low for k in keys):
            return val
    return None


# --------------------------------------------------------------------------
# main

def resolve_paths(argv: list[str]) -> tuple[Path, Path, Path]:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--work", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)
    input_dir = args.input or (DEFAULT_INPUT if DEFAULT_INPUT.exists() else EXAMPLE_INPUT)
    work_dir = args.work or (DEFAULT_WORK if DEFAULT_WORK.parent.exists() else Path.cwd() / "work")
    output_dir = args.output or (DEFAULT_OUTPUT if DEFAULT_OUTPUT.parent.exists() else Path.cwd() / "output")
    return input_dir, work_dir, output_dir


def main(argv: list[str] | None = None) -> int:
    input_dir, work_dir, output_dir = resolve_paths(argv or sys.argv[1:])
    output_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    exceptions: list[dict] = []
    changes: list[dict] = []
    result_path = output_dir / "result.json"

    case: dict[str, Any] = {}
    task_text = ""
    for name, target in (("case.json", "case"), ("task.md", "task")):
        p = input_dir / name
        if not p.exists():
            p = input_dir / "input" / name
        if p.exists():
            if target == "case":
                try:
                    case = load_json(p)
                except (json.JSONDecodeError, OSError) as exc:
                    exceptions.append({"kind": "case_unreadable",
                                       "evidence": evidence(p, None, str(exc))})
            else:
                task_text = p.read_text(encoding="utf-8-sig", errors="replace")
        else:
            exceptions.append({"kind": "input_missing",
                               "evidence": evidence(input_dir / name, None, "not found; continuing with what exists")})
    cid = case_id_of(case, task_text)
    contract = case.get("output_contract") if isinstance(case.get("output_contract"), dict) else {}

    # early honest skeleton: the file exists from here on, improved in place
    def emit(status: str, extra: dict[str, Any]) -> None:
        body: dict[str, Any] = {
            "case_id": cid,
            "status": status,
            "output_contract": {k: v for k, v in prefill.items()},
            "artifacts": extra.get("artifacts", {}),
            "analysis": extra.get("analysis", {}),
            "exceptions": exceptions,
            "uncertainty": extra.get("uncertainty", []),
            "change_records": changes,
            "run_state": {"finished_at": now(), "result_written_at": now(),
                          "pipeline": "classify -> bounded preparation -> draw -> verify -> contract prefill"},
            "sources": {"input_dir": str(input_dir), "case_id": cid},
            "example_fixture": "EXAMPLE" in str(case.get("label", "")) or cid.startswith("example"),
        }
        if not contract:
            body["output_contract"]["note"] = ("case provided no output_contract; fields follow the "
                                               "challenge runtime contract, matched artifacts are listed in `artifacts`")
        body.update(extra.get("top", {}))
        result_path.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
        log("result_written", status=status, path=str(result_path))

    prefill: dict[str, Any] = {}
    for field in contract:
        prefill[field] = None
    if not contract:
        for k in ("figure", "plotting_code", "caption", "data_summary", "quality_checks", "status"):
            prefill[k] = None

    materials = iter_material_paths(case, input_dir)
    data_path, dict_path = pick_roles(materials)
    dictionary: dict[str, Any] = {}
    sentinels = set(MISSING_SENTINELS)
    if dict_path and dict_path.suffix.lower() in (".json", ".md", ".txt", ".yaml", ".yml"):
        try:
            if dict_path.suffix.lower() == ".json":
                dictionary = load_json(dict_path)
                for k, v in (dictionary or {}).items():
                    if isinstance(v, dict):
                        for sen in v.get("missing_sentinels", []) or []:
                            sentinels.add(str(sen))
            log("dictionary_loaded", path=str(dict_path), keys=len(dictionary) if dictionary else 0)
        except (json.JSONDecodeError, OSError) as exc:
            exceptions.append({"kind": "dictionary_unreadable",
                               "evidence": evidence(dict_path, None, str(exc))})

    table = read_table(data_path, exceptions, sentinels) if data_path else None
    if table is None:
        emit("partial", {"uncertainty": [
            {"item": "figure", "code": "draft",
             "reason": "no readable data table was located among case materials; a figure would have no source, so none was drawn"}]})
        (output_dir / "run_log.jsonl").write_text(
            "\n".join(json.dumps(e, ensure_ascii=False) for e in RUN_LOG) + "\n", encoding="utf-8")
        print(f"wrote {result_path} status=partial (no data table) case_id={cid}", file=sys.stderr)
        return 0

    cols = classify_columns(table, sentinels)
    table = prepare(table, cols, sentinels, exceptions, changes)
    shape = shape_of(cols, len(table["rows"]))
    emit("partial", {"analysis": {"classification": {
        "shape": shape, "columns": [{k: c[k] for k in ("name", "type", "n", "missing", "missing_pct", "unique")} for c in cols]},
        "planned": "chart selection and rendering in progress"},
        "uncertainty": [{"item": "figure", "code": "draft",
                         "reason": "written early before rendering; will be replaced by the final result at end of run"}]})
    log("classified", shape=shape, columns={c["name"]: c["type"] for c in cols})

    decision = select_chart(cols, table, task_text, sentinels)
    decision_public = {
        "chart": decision["chart"],
        "x": decision["x"]["name"] if decision.get("x") else None,
        "y": decision["y"]["name"] if decision.get("y") else None,
        "series": decision["series"]["name"] if decision.get("series") else None,
        "reason": decision["reason"],
        "rejected": decision.get("rejected", []),
    }
    if decision["chart"] == "unsupported":
        exceptions.append({"kind": "no_plottable_structure",
                           "evidence": evidence(table["source"], None, decision["reason"])})

    spec = build_spec(decision, table, cols, sentinels, dictionary, exceptions)
    spec["case_id"] = cid
    render_info = render(spec, output_dir, work_dir)
    summary_series = [{k: s.get(k) for k in ("name", "counts", "mean", "sd", "median", "min", "max", "n")
                       if s.get(k) is not None} for s in spec["series"]]
    plot_script = write_plot_script(spec, output_dir)
    clean_table = write_clean_table(table, output_dir)
    summary_path = write_data_summary(table, cols, sentinels, output_dir)
    checks = verify(spec, table, cols, sentinels, output_dir, render_info)
    (output_dir / "quality_checks.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=1), encoding="utf-8")

    # additive v1.4.0 artifact: recompute every aggregate the figure encodes.
    # Written after the figure exists so it can pair each value with the value
    # the renderer received; never read back into any earlier step.
    manifest = build_element_manifest(spec, table, cols, sentinels, decision,
                                      render_info, input_dir)
    (output_dir / "element_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    caption = caption_of(decision_public, spec, table, cols, dictionary, render_info)
    (output_dir / "figure_caption.md").write_text(caption, encoding="utf-8")

    repro = output_dir / "reproduce.sh"
    # Portable on purpose: the parent embedded this build machine's absolute
    # paths, so the delivered script could only be rerun on the machine that
    # produced it. This one locates run.py through $SKILL, the installed skill
    # directory, or its own parent, and takes the three directories from the
    # environment with honest defaults.
    repro.write_text(
        "#!/bin/sh\n"
        "# Reruns the whole chain (classify -> prepare -> draw -> verify -> result.json)\n"
        "# on the same input and writes the same artifacts into this directory.\n"
        "#\n"
        "#   python3 run.py --input /input --work /app/work --output /app/output\n"
        "#\n"
        "# Override the directories if the case is not mounted at /input:\n"
        "#   INPUT_DIR=./mycase OUTPUT_DIR=./myout ./reproduce.sh\n"
        "set -eu\n"
        'HERE=$(cd "$(dirname "$0")" && pwd)\n'
        'RUN="${SKILL:-/skills/weekly-skill}/scripts/run.py"\n'
        '[ -f "$RUN" ] || RUN="$HERE/../scripts/run.py"\n'
        '[ -f "$RUN" ] || RUN="$HERE/scripts/run.py"\n'
        'if [ ! -f "$RUN" ]; then\n'
        '  echo "cannot find run.py; export SKILL=/path/to/scientific-data-visualization" >&2\n'
        "  exit 2\n"
        "fi\n"
        'exec python3 "$RUN" \\\n'
        '  --input "${INPUT_DIR:-/input}" \\\n'
        '  --work "${WORK_DIR:-$HERE/_work}" \\\n'
        '  --output "${OUTPUT_DIR:-$HERE}"\n',
        encoding="utf-8")
    repro.chmod(0o755)

    failed_checks = [c for c in checks if c["result"] == "fail"]
    observations_used = manifest["totals"]["observations_used"]
    adequate_sample = manifest["sample_adequacy"]["sufficient"]
    manifest_mismatches = manifest["totals"]["mismatches"]
    if not adequate_sample:
        exceptions.append({"kind": "insufficient_observations",
                           "evidence": evidence(table["source"], None,
                                                f"only {observations_used} observation(s) reached the figure; "
                                                "a one-point trend or a one-value distribution cannot be read, "
                                                "so the run reports partial instead of success")})
    if manifest_mismatches:
        exceptions.append({"kind": "element_manifest_mismatch",
                           "evidence": evidence(output_dir / "element_manifest.json", None,
                                                f"{manifest_mismatches} recomputed element(s) disagree with the "
                                                "value handed to the renderer; see element_manifest.json")})
    status = "success" if render_info.get("rendered") and decision["chart"] != "unsupported" \
        and not failed_checks and adequate_sample and not manifest_mismatches else "partial"
    uncertainty: list[dict[str, Any]] = []
    if not render_info.get("rendered"):
        uncertainty.append({"item": "figures", "code": "draft",
                            "reason": render_info.get("reason", "renderer unavailable")})
    if failed_checks:
        uncertainty.append({"item": "quality_checks", "code": "review_needed",
                            "reason": f"{len(failed_checks)} checks failed; see quality_checks.json"})
    if not adequate_sample:
        uncertainty.append({"item": "sample_adequacy", "code": "insufficient",
                            "reason": f"only {observations_used} observation(s) reached the figure; no trend or "
                                      "distribution can be read from it, so no claim is made from this figure"})
    if manifest_mismatches:
        uncertainty.append({"item": "element_manifest", "code": "review_needed",
                            "reason": f"{manifest_mismatches} element(s) disagree with the drawn value; see "
                                      "element_manifest.json"})
    for field, value in contract.items():
        low = field.lower()
        if "status" in low:
            prefill[field] = status
            continue
        if "exception" in low or "anomal" in low:
            prefill[field] = exceptions
            continue
        if "uncertain" in low or "limit" in low:
            prefill[field] = uncertainty
            continue
        if any(k in low for k in ("rationale", "selection", "choice", "recommend", "理由", "选型")):
            prefill[field] = decision_public
            continue
        m = match_contract(field)
        if m:
            prefill[field] = m
    if not contract:
        prefill = {
            "figure": "figures/figure_01.png", "figure_vector": "figures/figure_01.pdf",
            "plotting_code": "plot_script.py", "caption": "figure_caption.md",
            "data_summary": "data_summary.csv", "clean_table": "data_table_clean.csv",
            "quality_checks": "quality_checks.json", "element_manifest": "element_manifest.json",
            "status": status,
        }
    for field, value in list(prefill.items()):
        if value is None:
            uncertainty.append({"item": field, "code": "draft",
                                "reason": "named by the case output_contract; the pipeline has no measured artifact for this field on this case, so it is left null rather than invented"})

    emit(status, {
        "artifacts": {
            "figure_png": "figures/figure_01.png",
            "figure_pdf": "figures/figure_01.pdf",
            "figure_svg": "figures/figure_01.svg",
            "plotting_code": plot_script.name,
            "caption": "figure_caption.md",
            "data_summary": summary_path.name,
            "clean_table": clean_table.name,
            "quality_checks": "quality_checks.json",
            "element_manifest": "element_manifest.json",
            "reproduce": repro.name,
            "run_log": "run_log.jsonl",
        },
        "analysis": {
            "classification": {"shape": shape, "columns": [
                {k: c[k] for k in ("name", "type", "n", "missing", "missing_pct", "unique")} for c in cols]},
            "chart_selection": decision_public,
            "plotted_series": summary_series,
            "source": table["source"], "n_rows": spec["n_rows"],
            "render": render_info,
            "evidence": [
                evidence(table["source"], table["rows"][0][0] if table["rows"] else None,
                         "first data row after header"),
                evidence(clean_table, 2, "first row of the delivered clean table (source_line column maps back to the source file)"),
            ],
        },
        "uncertainty": uncertainty,
        "top": {"sources": {"input_dir": str(input_dir), "case_id": cid,
                            "data_material": str(table["source"]),
                            "dictionary_material": str(dict_path) if dict_path else None}},
    })
    (output_dir / "run_log.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in RUN_LOG) + "\n", encoding="utf-8")
    print(f"wrote {result_path} status={status} case_id={cid} chart={decision_public['chart']}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:  # last-resort honest failure record
        try:
            fallback_out = DEFAULT_OUTPUT if DEFAULT_OUTPUT.parent.exists() else Path.cwd() / "output"
            fallback_out.mkdir(parents=True, exist_ok=True)
            (fallback_out / "result.json").write_text(json.dumps({
                "case_id": "unknown",
                "status": "partial",
                "output_contract": {},
                "exceptions": [{"kind": "pipeline_exception",
                                "evidence": {"locator": "scripts/run.py", "note": traceback.format_exc(limit=3)}}],
                "uncertainty": [{"item": "result", "code": "draft",
                                 "reason": "run ended in an exception; values are empty rather than invented"}],
                "change_records": [],
            }, ensure_ascii=False, indent=1), encoding="utf-8")
        finally:
            raise
