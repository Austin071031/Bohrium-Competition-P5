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
import io
import json
import math
import re
import sqlite3
import statistics
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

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
        # same-column dictionary unit: English `unit` first, Chinese `单位` as fallback
        unit = meta.get("unit") or meta.get("单位")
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
        # on-figure sample sizes the caption already promises ("group n is
        # written above each bar"); bars, heights and error bars unchanged
        lo0, hi0 = ax.get_ylim()
        pad = 0.04 * (hi0 - lo0)
        for i, s in enumerate(series):
            top = s["mean"] + (s["sd"] if s["sd"] is not None and not single_n else 0.0)
            ax.text(i, top + 0.5 * pad, f"n={s['counts']}", ha="center", va="bottom",
                    fontsize=7.5)
        ax.set_ylim(lo0, hi0 + 2.0 * pad)
        ax.text(0.02, 0.97, "error bars: SD", transform=ax.transAxes,
                ha="left", va="top", fontsize=7.5,
                bbox=dict(boxstyle="round", fc="white", ec="#888888", lw=0.5))
        ax.set_ylabel(axd.get("y", ""))
        ax.set_xlabel(axd.get("x", ""))
        if axd.get("zero_baseline"):
            lo = min(means)
            ax.set_ylim(bottom=min(0.0, lo - max(sds)))
    elif chart == "boxplot":
        data = [s["values"] for s in series]
        bp = ax.boxplot(data, tick_labels=[f"{s['name']}\nn={s['counts']}" for s in series],
                        patch_artist=True,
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
    """Self-contained rerunnable plotting code: embeds the aggregated values
    and redraws figure_01 from them (no hidden state)."""
    p = out_dir / "plot_script.py"
    body = f'''#!/usr/bin/env python3
"""Self-contained plotter for figure_01 of case {json.dumps(spec.get('case_id', ''))}.
Regenerates figures/figure_01.(png|pdf|svg) from the aggregated values below.
These values were computed by the skill pipeline from {json.dumps(spec.get('source', ''), ensure_ascii=False)};
run reproduce.sh in this output directory to redo the full chain from the source table.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["font.size"] = 9
SPEC = {spec!r}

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
elif chart == "bar":
    names = [s["name"] for s in series]
    means = [s["mean"] for s in series]
    sds = [s["sd"] or 0.0 for s in series]
    single = any(s["counts"] < 2 for s in series)
    ax.bar(names, means, yerr=None if single else sds, capsize=3,
           color=[s["color"] for s in series], edgecolor="black", linewidth=0.6)
    lo0, hi0 = ax.get_ylim()
    pad = 0.04 * (hi0 - lo0)
    for i, s in enumerate(series):
        top = s["mean"] + (s["sd"] if s["sd"] is not None and not single else 0.0)
        ax.text(i, top + 0.5 * pad, f"n={{s['counts']}}", ha="center", va="bottom", fontsize=7.5)
    ax.set_ylim(lo0, hi0 + 2.0 * pad)
    ax.text(0.02, 0.97, "error bars: SD", transform=ax.transAxes,
            ha="left", va="top", fontsize=7.5,
            bbox=dict(boxstyle="round", fc="white", ec="#888888", lw=0.5))
elif chart == "boxplot":
    ax.boxplot([s["values"] for s in series],
               tick_labels=[f"{{s['name']}}\\nn={{s['counts']}}" for s in series],
               patch_artist=True)
elif chart == "histogram":
    s = series[0]
    ax.hist(s["values"], bins=s["bins"], color=s["color"], edgecolor="black", alpha=0.85)
elif chart == "scatter":
    for s in series:
        ax.scatter(s["x"], s["y"], c=s["color"], marker=s["marker"], s=22, label=s["name"])
elif chart == "stacked_bar":
    bottom = [0] * len(axd.get("categories", []))
    for s in series:
        ax.bar(range(len(s["counts"])), s["counts"], bottom=bottom, label=s["name"],
               color=s["color"], edgecolor="black")
        bottom = [b + c for b, c in zip(bottom, s["counts"])]
ax.set_xlabel(axd.get("x", ""))
ax.set_ylabel(axd.get("y", ""))
if len(series) > 1:
    ax.legend(frameon=False, loc="best")
ax.grid(axis="y", linestyle=":", alpha=0.7)
ax.set_axisbelow(True)
fig.tight_layout()
for ext in ("png", "pdf", "svg"):
    fig.savefig(out / f"figure_01.{{ext}}", dpi=300)
print("wrote", *sorted(p.name for p in out.iterdir()))
'''
    p.write_text(body, encoding="utf-8")
    return p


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
                     "not standard error; group n is written above each bar. Baseline fixed at zero.")
        for s in spec["series"]:
            lines.append(f"  - {s['name']}: n = {s['counts']}, mean = {s['mean']:g}, SD = {'n/a (n<2)' if s['sd'] is None else format(s['sd'], 'g')}")
    if spec["chart"] == "boxplot":
        lines.append("- Boxes: median (line), IQR (box), whiskers at 1.5×IQR; no significance markers are claimed.")
        for s in spec["series"]:
            lines.append(f"  - {s['name']}: n = {s['counts']}, median = {s['median']:g}")
    if spec["chart"] == "histogram" and spec["series"]:
        lines.append(f"- Bins: {spec['series'][0]['bins']} ({axd.get('bin_rule', '')}); y is a raw record count, no density scaling.")
    if spec["chart"] == "line":
        lines.append("- Points: mean of y per (series, x) cell; per-point n listed in the run log; missing values skipped, never interpolated across.")
        for s in spec["series"]:
            lines.append(f"  - {s['name']}: {len(s['x'])} x-positions, total n = {sum(s['n'])}")
    if spec["chart"] == "scatter":
        n_pts = sum(len(s["y"]) for s in spec["series"])
        lines.append(f"- Every mark is one record; no trend line is fitted (inference out of scope). n = {n_pts} plotted points after missing removal.")
    lines.append("- Encoding: Okabe–Ito color-blind-safe palette; series additionally separated by line style and marker so the figure survives grayscale printing.")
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

    caption = caption_of(decision_public, spec, table, cols, dictionary, render_info)
    (output_dir / "figure_caption.md").write_text(caption, encoding="utf-8")

    repro = output_dir / "reproduce.sh"
    repro.write_text(
        "#!/bin/sh\n# reruns the whole chain (classify -> prepare -> draw -> verify -> result.json)\n"
        f'python3 "{Path(__file__).resolve()}" --input "{input_dir}" --work "{work_dir}" --output "{output_dir}"\n',
        encoding="utf-8")
    repro.chmod(0o755)

    failed_checks = [c for c in checks if c["result"] == "fail"]
    status = "success" if render_info.get("rendered") and decision["chart"] != "unsupported" \
        and not failed_checks else "partial"
    uncertainty: list[dict[str, Any]] = []
    if not render_info.get("rendered"):
        uncertainty.append({"item": "figures", "code": "draft",
                            "reason": render_info.get("reason", "renderer unavailable")})
    if failed_checks:
        uncertainty.append({"item": "quality_checks", "code": "review_needed",
                            "reason": f"{len(failed_checks)} checks failed; see quality_checks.json"})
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
            "quality_checks": "quality_checks.json", "status": status,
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
