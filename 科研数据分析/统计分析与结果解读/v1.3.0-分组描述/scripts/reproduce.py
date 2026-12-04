#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""statistical-analysis-interpretation reproduce entry point.

One command runs the whole five-stage pipeline:

  1. classify   - read /input (case.json + task.md + data files), decide the design
  2. repair     - bounded, logged cleaning: missing / outliers / duplicates / types
  3. analyze    - assumption checks, test selection, effect sizes, CIs, interpretation
  4. verify     - check result.json against the case's output_contract
  5. prefill    - write /app/output/result.json with determinable fields, no FILL

Usage:
  python3 reproduce.py --input /input --work /app/work --output /app/output
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import sqlite3
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stat_engine as se  # noqa: E402

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: E402
    HAS_MPL = True
except Exception:  # noqa: BLE001
    HAS_MPL = False


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log_change(records, action, obj, evidence, result, note=""):
    records.append({
        "time": now_iso(),
        "action": action,
        "object": obj,
        "evidence": evidence,
        "result": result,
        "note": note,
    })


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return Path(path).read_text(encoding="utf-8", errors="replace")


# --------------------------------------------------------------------------- #
# stage 1: classify (load inputs and decide the design)
# --------------------------------------------------------------------------- #
def load_case_and_task(input_dir):
    input_dir = Path(input_dir)
    case = {}
    task_text = ""
    task_path = None
    for name in ("case.json", "input.json", "data.json"):
        p = input_dir / name
        if p.exists():
            try:
                case = json.loads(read_text(p))
            except Exception as exc:  # noqa: BLE001
                case = {"_parse_error": f"{name}: {exc}"}
            break
    if not isinstance(case, dict):
        case = {}
    if not case:
        # fall back to any single top-level json that is not a data dump
        for p in sorted(input_dir.glob("*.json")):
            if p.name in ("case.json", "input.json", "data.json"):
                continue
            try:
                candidate = json.loads(read_text(p))
            except Exception:  # noqa: BLE001
                continue
            if isinstance(candidate, dict) and any(
                k in candidate for k in ("case_id", "output_contract", "contract", "id")):
                case = candidate
                break
    for name in ("task.md", "task.txt", "instruction.md"):
        p = input_dir / name
        if p.exists():
            task_path = p
            task_text = read_text(p)
            break
    return case, task_text, task_path


def find_data_files(input_dir):
    input_dir = Path(input_dir)
    out = []
    for p in sorted(input_dir.iterdir()):
        if p.is_file() and p.suffix.lower() in (".csv", ".tsv", ".json", ".db", ".sqlite", ".sqlite3"):
            if p.name in ("case.json", "input.json", "data.json"):
                continue
            out.append(p)
    return out


def _case_id(case, input_dir):
    for key in ("case_id", "caseId", "id", "case", "task_id"):
        v = case.get(key)
        if v and not isinstance(v, (dict, list)):
            return str(v)
    return Path(input_dir).name or "unknown"


def _load_tabular_from_json(obj, source_label):
    """Coerce common JSON shapes into a DataFrame."""
    if isinstance(obj, list):
        if all(isinstance(r, dict) for r in obj):
            return pd.DataFrame(obj)
        if all(isinstance(r, list) for r in obj):
            return pd.DataFrame(obj)
        return pd.DataFrame({"value": obj})
    if isinstance(obj, dict):
        for key in ("columns", "fields", "schema"):
            if key in obj and isinstance(obj[key], list):
                cols = obj[key]
                for dkey in ("data", "rows", "records", "values"):
                    if dkey in obj:
                        rows = obj[dkey]
                        if isinstance(rows, list) and all(isinstance(r, list) for r in rows):
                            return pd.DataFrame(rows, columns=cols)
        if all(isinstance(v, list) for v in obj.values()):
            try:
                return pd.DataFrame(obj)
            except Exception:  # noqa: BLE001
                pass
        if all(not isinstance(v, (list, dict)) for v in obj.values()):
            return pd.DataFrame([obj])
    return None


def load_dataframe(case, data_files, work_dir):
    """Return (DataFrame, provenance_list). Tries, in order:
    case.json embedded data, a file named by case.json, then the first data file."""
    prov = []
    # 1) embedded data
    for key in ("data", "dataset", "table", "records", "rows", "values", "samples"):
        if key in case and case[key] is not None:
            df = _load_tabular_from_json(case[key], f"case.json[{key}]")
            if df is not None and not df.empty:
                prov.append({"source": f"case.json:{key}", "n_rows": int(df.shape[0]),
                             "n_cols": int(df.shape[1])})
                return df, prov
    # 2) file referenced by case.json
    for key in ("data_path", "dataset_path", "file", "path", "table", "db_path", "database"):
        v = case.get(key)
        if isinstance(v, str):
            candidate = Path(v)
            if not candidate.is_absolute():
                candidate = Path("/input") / candidate
            if candidate.exists() and candidate.suffix.lower() in (".csv", ".tsv", ".json", ".db", ".sqlite", ".sqlite3"):
                df, p = _read_file(candidate)
                if df is not None and not df.empty:
                    prov.append({"source": f"case.json:{key}={v}", "n_rows": int(df.shape[0]),
                                 "n_cols": int(df.shape[1])})
                    return df, prov
    # 3) first data file
    for fp in data_files:
        df, p = _read_file(fp)
        if df is not None and not df.empty:
            prov.append({"source": str(fp), "n_rows": int(df.shape[0]),
                         "n_cols": int(df.shape[1])})
            return df, prov
    return None, prov


def _read_file(fp):
    fp = Path(fp)
    suffix = fp.suffix.lower()
    try:
        if suffix == ".csv":
            return pd.read_csv(fp), f"read {fp}"
        if suffix == ".tsv":
            return pd.read_csv(fp, sep="\t"), f"read {fp}"
        if suffix == ".json":
            return _load_tabular_from_json(json.loads(read_text(fp)), str(fp)), f"read {fp}"
        if suffix in (".db", ".sqlite", ".sqlite3"):
            return _read_sqlite(fp), f"read sqlite {fp}"
    except Exception as exc:  # noqa: BLE001
        return None, f"read {fp} failed: {exc}"
    return None, f"unsupported suffix {suffix}"


def _read_sqlite(fp):
    con = sqlite3.connect(f"file:{fp}?mode=ro", uri=True)
    try:
        tables = pd.read_sql_query(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'",
            con)
        names = list(tables["name"]) if not tables.empty else []
        if not names:
            return None
        target = names[0]
        if len(names) > 1:
            # prefer a table whose name looks like the dataset rather than a lookup table
            for nm in names:
                if re.search(r"(data|record|sample|obs|case|wine|iris|concrete)", nm, re.I):
                    target = nm
                    break
        return pd.read_sql_query(f'SELECT * FROM "{target}"', con)
    finally:
        con.close()


def _col_kind(series):
    """Classify a column as numeric / categorical / datetime-ish / id-like.

    Integer columns that look like small contiguous level codes (e.g. a 1/2/3
    class label) and columns whose name signals a grouping factor are classified
    as categorical, so they are used as group columns instead of being treated
    as numeric measures and silently dropped from the comparison.
    """
    name = str(series.name) if series.name is not None else ""
    if re.search(r"(id|uuid|index|row|序号|编号|subject_id|sample_id|patient_id)$", name, re.I):
        return "id"
    # strong grouping/label name signals
    if re.search(r"(^|[_\s])(group|class|label|category|species|cohort|arm|分组|组别|类别|种类)", name, re.I):
        return "categorical"
    non_null = series.dropna()
    if non_null.empty:
        return "empty"
    if pd.api.types.is_numeric_dtype(series):
        is_int = pd.api.types.is_integer_dtype(series) or bool((non_null.astype(float) % 1 == 0).all())
        if is_int:
            n_unique = int(non_null.nunique())
            vals = non_null.astype(float)
            lo, hi = float(vals.min()), float(vals.max())
            # contiguous small-integer codes (0..k or 1..k) are group/label candidates
            code_like = lo >= 0 and hi <= n_unique + 1 and n_unique <= 12
            if code_like:
                return "categorical"
        return "numeric"
    coerced = pd.to_numeric(non_null, errors="coerce")
    if coerced.notna().mean() >= 0.9:
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(series) or (
        pd.api.types.is_string_dtype(series) and non_null.astype(str).str.match(r"^\d{4}-\d{2}-\d{2}").mean() > 0.8):
        return "datetime"
    n_unique = int(non_null.nunique())
    if n_unique <= max(2, int(0.2 * len(non_null))) or n_unique <= 12:
        return "categorical"
    return "text"


def detect_columns(df):
    kinds = {c: _col_kind(df[c]) for c in df.columns}
    numerics = [c for c, k in kinds.items() if k == "numeric"]
    categoricals = [c for c, k in kinds.items() if k == "categorical"]
    return kinds, numerics, categoricals


def _mentioned_columns(task_text, df):
    mentioned = []
    if not task_text:
        return mentioned
    for c in df.columns:
        if str(c) in task_text:
            mentioned.append(c)
    return mentioned


_TARGET_WORDS = re.compile(
    r"(strength|target|outcome|dependent|response|score|result|强度|结果|目标|结局|评分|产量|浓度)", re.I)


def _guess_target(df, numerics, task_text):
    """Guess the outcome/target column for a prediction task when case.json
    does not declare one. Prefer name semantics, then the last numeric column
    (the conventional target position)."""
    for c in df.columns:
        if c in numerics and _TARGET_WORDS.search(str(c)):
            return c
    if numerics:
        return numerics[-1]
    return None


def classify(case, task_text, df):
    kinds, numerics, categoricals = detect_columns(df)
    mentioned = _mentioned_columns(task_text, df)
    lower = (task_text or "").lower()
    plan = {
        "task_type": "descriptive",
        "group_col": None,
        "measure_cols": numerics[:],
        "x_col": None,
        "y_col": None,
        "paired": False,
        "rationale": [],
        "column_kinds": {c: k for c, k in kinds.items()},
    }
    has_words = lambda *ws: any(w in lower for w in ws)  # noqa: E731

    target_col = None
    for key in ("target", "outcome", "dependent", "y", "label", "class", "group"):
        if key in case and isinstance(case[key], str) and case[key] in df.columns:
            target_col = case[key]
            break

    # paired design signal
    if has_words("paired", "配对", "before", "after", "前后", "baseline", "随访"):
        plan["paired"] = True

    # prediction / regression signal (separate from correlation)
    if has_words("regression", "回归", "predict", "预测"):
        y = target_col or _guess_target(df, numerics, task_text)
        xs = [c for c in numerics if c != y]
        if y and xs:
            plan["task_type"] = "regression"
            plan["y_col"] = y
            plan["x_col"] = xs[0]
            plan["predictors"] = xs
            plan["rationale"].append(
                f"prediction signal; y={y}, predictors={xs}")
            return plan
        if y:
            plan["task_type"] = "regression"
            plan["y_col"] = y
            plan["x_col"] = None
            plan["predictors"] = []
            plan["rationale"].append("prediction signal but no predictor columns")
            return plan

    # correlation / association signal
    if has_words("correlation", "相关", "association", "关联"):
        y = target_col or (mentioned[-1] if mentioned and mentioned[-1] in numerics else None)
        xs = [c for c in numerics if c != y]
        if y and xs:
            plan["task_type"] = "correlation"
            plan["y_col"] = y
            plan["x_col"] = xs[0]
            plan["rationale"].append(f"correlation signal; y={y}, x={xs[0]}")
            return plan
        if y:
            plan["task_type"] = "correlation"
            plan["y_col"] = y
            plan["rationale"].append("correlation signal with single numeric target")
            return plan

    # group comparison signal
    if categoricals or has_words("compare", "comparison", "difference", "差异", "比较", "组间", "两组", "三组", "group", "anova", "t-test", "t test", "检验"):
        group_col = None
        if target_col in categoricals:
            group_col = target_col
        elif categoricals:
            # pick the categorical with the fewest levels as the grouping factor
            group_col = sorted(categoricals, key=lambda c: df[c].nunique())[0]
        if group_col is not None:
            plan["group_col"] = group_col
            n_groups = df[group_col].dropna().nunique()
            plan["task_type"] = "two_group" if n_groups == 2 else "multi_group"
            plan["measure_cols"] = [c for c in numerics if c != group_col]
            plan["rationale"].append(
                f"group comparison: factor={group_col} ({n_groups} levels)")
            return plan

    plan["rationale"].append("no stronger signal; fall back to descriptive statistics")
    return plan


# --------------------------------------------------------------------------- #
# data dictionary + units (field semantics)
# --------------------------------------------------------------------------- #
_UNIT_PATTERNS = [
    (r"μg/ml|ug/ml|mcg/ml", "μg/mL"),
    (r"mg/ml", "mg/mL"),
    (r"mg/dl", "mg/dL"),
    (r"μg|ug|mcg", "μg"),
    (r"\bmg\b", "mg"),
    (r"\bkg\b", "kg"),
    (r"\bg\b", "g"),
    (r"mmol/l", "mmol/L"),
    (r"μmol/l|umol/l", "μmol/L"),
    (r"\bcm\b", "cm"),
    (r"\bmm\b", "mm"),
    (r"\bml\b", "mL"),
    (r"\b%", "%"),
    (r"\bdays?\b", "days"),
    (r"\byears?\b", "years"),
]


def detect_units(df, task_text):
    """Return {column: unit_or_None}. Unit comes from the column name first,
    then from a task.md mention. A None value means no stated unit."""
    units = {}
    for c in df.columns:
        name = str(c)
        found = None
        for pat, unit in _UNIT_PATTERNS:
            if re.search(pat, name, re.I):
                found = unit
                break
        if found is None and task_text:
            for pat, unit in _UNIT_PATTERNS:
                if re.search(pat, task_text, re.I):
                    found = unit
                    break
        units[c] = found
    return units


def build_data_dictionary(df, kinds, plan, units):
    """Field-by-field semantics: kind, role (group/measure/target/id/other),
    unit, and whether the unit is stated. This is the readable data dictionary
    the task asks the analyst to read before computing."""
    dictionary = {}
    group_col = plan.get("group_col")
    y_col = plan.get("y_col")
    x_col = plan.get("x_col")
    for c in df.columns:
        kind = kinds.get(c, "other")
        role = "other"
        if c == group_col:
            role = "group"
        elif c == y_col:
            role = "target"
        elif c == x_col:
            role = "predictor"
        elif kind == "id":
            role = "id"
        elif kind == "numeric":
            role = "measure"
        dictionary[c] = {
            "kind": kind,
            "role": role,
            "unit": units.get(c),
            "unit_stated": units.get(c) is not None,
        }
    return dictionary


# --------------------------------------------------------------------------- #
# stage 3: analyze
# --------------------------------------------------------------------------- #
def _primary_test(results):
    """Return (key, test_dict) of the primary hypothesis test for the design.
    For regression designs the regression entry (R² / slope) is preferred over
    the pairwise correlation entry."""
    plan = results.get("plan") or {}
    task_type = plan.get("task_type")
    tests = results.get("tests") or {}
    if task_type == "regression":
        for key, t in tests.items():
            if isinstance(t, dict) and key.startswith("regression(") and t.get("r_squared") is not None:
                return key, t
    for key, t in tests.items():
        if isinstance(t, dict) and t.get("test"):
            return key, t
    return None, None


def _effect_size_of(test, task_type):
    es = test.get("effect_size") or {}
    if isinstance(es, dict):
        for nm in ("d", "hedges_g", "rank_biserial_r", "eta_squared", "omega_squared",
                   "epsilon_squared", "cramers_v", "r"):
            if nm in es and es[nm] is not None:
                return nm, es[nm], es.get("ci95")
    if task_type == "regression" and isinstance(test.get("r_squared"), (int, float)):
        return "r_squared", float(test["r_squared"]), None
    return None, None, None


def _r_squared_label(v):
    if v is None:
        return None
    v = abs(float(v))
    return "small" if v < 0.02 else "medium" if v < 0.13 else "large"


def build_conclusion(results, plan, report, units, case_id):
    """Structured conclusion: bind the primary test, effect size and CI to a
    specific verdict, separate statistical from practical significance, and
    list what still needs a human (unit confirmation, assumption failures)."""
    task_type = plan.get("task_type")
    key, t = _primary_test(results)
    if t is None:
        return {
            "case_id": case_id,
            "verdict": "not_testable",
            "reason": "no hypothesis test was applicable; descriptive statistics only",
            "primary_measure": None,
            "primary_test": None,
            "p_value": None,
            "effect_size": None,
            "ci95": None,
            "practical_significance": None,
            "caveats": ["descriptive statistics only; no group or target design detected"],
            "needs_human_review": [],
        }
    sig = t.get("significant")
    p = t.get("p_value")
    if task_type in ("correlation", "regression"):
        verdict = "significant_association" if sig is True else (
            "no_significant_association" if sig is False else "undetermined")
    else:
        verdict = "significant_difference" if sig is True else (
            "no_significant_difference" if sig is False else "undetermined")
    es_name, es_value, es_ci = _effect_size_of(t, task_type)
    if es_name == "r_squared":
        es_label = _r_squared_label(es_value)
    else:
        es_label = se.interpret_effect(es_name, es_value) if es_name else None
    if es_ci is None and isinstance(t.get("effect_size"), dict):
        es_ci = t["effect_size"].get("ci95")
    primary_test = t.get("test")
    if not primary_test and task_type == "regression":
        primary_test = "simple linear regression"
    caveats = []
    if isinstance(t.get("normality"), dict):
        for nm, n in t["normality"].items():
            if isinstance(n, dict) and n.get("normal") is False:
                caveats.append(
                    f"group {nm} failed normality (Shapiro-Wilk p={n.get('p_value')}); "
                    "non-parametric / robust test used instead")
    if isinstance(t.get("homogeneity"), dict) and t["homogeneity"].get("homogeneous") is False:
        caveats.append("variance homogeneity rejected (Levene); Welch/robust method used")
    if t.get("_outlier_note"):
        caveats.append(t["_outlier_note"])
    if t.get("note"):
        caveats.append(t["note"])
    needs_human_review = []
    # unit / field-meaning confirmation: aggregate measure columns without a stated unit
    unstated = [c for c, kind in (plan.get("column_kinds") or {}).items()
                if kind == "numeric" and c not in (plan.get("group_col"), plan.get("y_col"))
                and not units.get(c)]
    if unstated:
        shown = ", ".join(str(c) for c in unstated[:6])
        more = "" if len(unstated) <= 6 else f" (+{len(unstated) - 6} more)"
        needs_human_review.append(
            f"confirm unit and field meaning for measure column(s) without a stated unit: {shown}{more}")
    if report.get("outliers"):
        needs_human_review.append(
            "outlier(s) flagged and retained; confirm whether they are measurement errors before a final report")
    return {
        "case_id": case_id,
        "verdict": verdict,
        "reason": None,
        "primary_measure": key,
        "primary_test": primary_test,
        "p_value": p,
        "effect_size": {"name": es_name, "value": es_value, "label": es_label},
        "ci95": es_ci,
        "practical_significance": es_label,
        "caveats": caveats,
        "needs_human_review": needs_human_review,
    }


# --------------------------------------------------------------------------- #
# stage 2: bounded mechanical repair
# --------------------------------------------------------------------------- #
def repair(df, plan, records, case_id):
    df = df.copy()
    report = {"missing": {}, "duplicates": {}, "outliers": {}, "type_coercions": [],
              "zero_variance": [], "constant_columns": []}
    kinds, numerics, categoricals = detect_columns(df)

    # coerce numeric-looking object columns
    for c in df.columns:
        if kinds.get(c) == "numeric" and pd.api.types.is_object_dtype(df[c]):
            before = df[c].copy()
            df[c] = pd.to_numeric(df[c], errors="coerce")
            n_new_nan = int(df[c].isna().sum() - before.isna().sum())
            if n_new_nan > 0:
                report["type_coercions"].append({
                    "column": c,
                    "coerced_non_numeric_to_nan": n_new_nan,
                    "rule": "numeric-looking string column coerced; unparseable values -> NaN (reported, not dropped)",
                })
                log_change(records, "type_coercion", c,
                           f"case {case_id}: column {c} had {n_new_nan} unparseable values",
                           "coerced to numeric with NaN", "values not silently dropped")

    # missing values (never silently imputed; reported only)
    for c in df.columns:
        n_missing = int(df[c].isna().sum())
        if n_missing > 0:
            report["missing"][c] = {
                "count": n_missing,
                "proportion": round(n_missing / max(1, len(df)), 4),
                "policy": "reported; pairwise-complete analysis (no zero-fill, no silent row drop)",
            }
            log_change(records, "missing_values_detected", c,
                       f"case {case_id}: column {c} has {n_missing} missing values",
                       "recorded, no imputation", "")

    # exact duplicates
    dup_mask = df.duplicated(keep=False)
    n_dup_rows = int(dup_mask.sum())
    if n_dup_rows > 0:
        dup_indices = [int(i) for i in df.index[dup_mask].tolist()]
        report["duplicates"] = {
            "duplicate_rows": n_dup_rows,
            "unique_after_dedup": int((~df.duplicated(keep="first")).sum()),
            "indices": dup_indices[:50],
            "rule": "exact duplicate rows removed keeping the first occurrence; count reported",
        }
        log_change(records, "deduplicate", "rows",
                   f"case {case_id}: {n_dup_rows} duplicate row occurrences at indices {dup_indices[:20]}",
                   "kept first occurrence", "sample size corrected before statistics")
        df = df[~df.duplicated(keep="first")].reset_index(drop=True)

    # outliers via IQR (flag only, never auto-delete)
    for c in numerics:
        x = pd.to_numeric(df[c], errors="coerce").dropna()
        if x.empty:
            continue
        q1, q3 = x.quantile(0.25), x.quantile(0.75)
        iqr = q3 - q1
        if iqr <= 0:
            continue
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        mask = (df[c] < lo) | (df[c] > hi)
        n_out = int(mask.sum())
        if n_out > 0:
            report["outliers"][c] = {
                "count": n_out,
                "bounds": [round(float(lo), 6), round(float(hi), 6)],
                "indices": [int(i) for i in df.index[mask].tolist()][:50],
                "policy": "flagged by 1.5*IQR rule; retained in analysis and reported (no auto-deletion)",
            }
            log_change(records, "outliers_flagged", c,
                       f"case {case_id}: column {c} has {n_out} values outside 1.5*IQR",
                       "flagged, retained", "outliers are reported, not silently removed")

    # zero-variance / constant columns
    for c in numerics:
        x = pd.to_numeric(df[c], errors="coerce").dropna()
        if x.empty:
            report["constant_columns"].append(c)
            continue
        if x.nunique() <= 1 or float(x.std(ddof=1) if len(x) > 1 else 0) == 0.0:
            report["zero_variance"].append(c)
            log_change(records, "zero_variance_detected", c,
                       f"case {case_id}: column {c} has zero variance",
                       "excluded from tests needing variance", "reported, not fabricated")

    return df, report


# --------------------------------------------------------------------------- #
# stage 3: analyze
# --------------------------------------------------------------------------- #
def analyze(df, plan, report, records, case_id):
    results = {"plan": plan, "descriptive": {}, "tests": {}, "interpretation": []}
    numerics = [c for c, k in plan["column_kinds"].items() if k == "numeric" and c in df.columns]

    for c in numerics:
        results["descriptive"][c] = se.describe(pd.to_numeric(df[c], errors="coerce"))

    group_col = plan.get("group_col")
    measure_cols = plan.get("measure_cols") or []

    if plan["task_type"] in ("two_group", "multi_group") and group_col and measure_cols:
        groups = sorted(df[group_col].dropna().unique().tolist())
        group_series = [pd.to_numeric(df[df[group_col] == g][c], errors="coerce").dropna()
                        for g in groups for c in measure_cols]
        # handle one measure column at a time
        for c in measure_cols:
            col_groups = [pd.to_numeric(df[df[group_col] == g][c], errors="coerce").dropna()
                          for g in groups]
            gnames = [str(g) for g in groups]
            if len(groups) == 2:
                res = se.two_group_test(col_groups[0], col_groups[1], gnames[0], gnames[1],
                                        paired=plan.get("paired", False))
            else:
                res = se.multi_group_test(col_groups, gnames)
            if c in report.get("outliers", {}):
                res["_outlier_note"] = (
                    f"{report['outliers'][c]['count']} outlier value(s) flagged and retained; "
                    "parametric estimates (mean, Cohen's d) are outlier-sensitive — prefer the "
                    "non-parametric result or re-run with a documented outlier policy")
            results["tests"][c] = res
            _add_interpretation(results, c, res, groups, gnames)

    elif plan["task_type"] in ("correlation", "regression") and plan.get("y_col"):
        y = plan["y_col"]
        xs = [c for c in numerics if c != y]
        for x in xs:
            r = se.correlation_test(pd.to_numeric(df[x], errors="coerce"),
                                    pd.to_numeric(df[y], errors="coerce"))
            results["tests"][f"corr({x}~{y})"] = r
            if plan["task_type"] == "regression":
                reg = se.regression_test(pd.to_numeric(df[x], errors="coerce"),
                                         pd.to_numeric(df[y], errors="coerce"))
                results["tests"][f"regression({y}~{x})"] = reg
        if not xs:
            results["tests"]["_note"] = "target column found but no predictor columns available"

    if plan["task_type"] in ("two_group", "multi_group") and group_col and measure_cols:
        dbg = {}
        for g in sorted(df[group_col].dropna().unique().tolist()):
            sub = df[df[group_col] == g]
            dbg[str(g)] = {
                c: se.describe(pd.to_numeric(sub[c], errors="coerce"))
                for c in measure_cols
            }
        results["descriptive_by_group"] = dbg

    results["interpretation"].append({
        "scope": "auto-generated plain-language summary; verify against the task wording",
        "text": _summarize(results, plan, report),
    })
    return results


def _add_interpretation(results, col, res, groups, gnames):
    txt = []
    if res.get("test"):
        sig = res.get("significant")
        p = res.get("p_value")
        txt.append(
            f"{col}: {res['test']} across groups {gnames}; p={p}"
            + (", significant at alpha=0.05" if sig is True else
               (", not significant at alpha=0.05" if sig is False else ", significance undetermined")))
        if res.get("rationale"):
            txt.append("method chosen because: " + "; ".join(res["rationale"]))
    es = res.get("effect_size") or {}
    if es.get("d") is not None:
        txt.append(f"{col}: Cohen's d={es['d']} (Hedges g={es.get('hedges_g')}, "
                   f"95% CI [{es.get('ci95', {}).get('low')}, {es.get('ci95', {}).get('high')}]) "
                   f"-> {se.interpret_effect('d', es['d'])}")
    if es.get("rank_biserial_r") is not None:
        txt.append(f"{col}: rank-biserial r={es['rank_biserial_r']} "
                   f"-> {se.interpret_effect('rank_biserial_r', es['rank_biserial_r'])}")
    if es.get("eta_squared") is not None:
        txt.append(f"{col}: eta^2={es['eta_squared']} (omega^2={es.get('omega_squared')}) "
                   f"-> {se.interpret_effect('eta_squared', es['eta_squared'])}")
    if es.get("epsilon_squared") is not None:
        txt.append(f"{col}: epsilon^2={es['epsilon_squared']} "
                   f"-> {se.interpret_effect('epsilon_squared', es['epsilon_squared'])}")
    if es.get("note"):
        txt.append(f"{col}: effect-size note: {es['note']}")
    if res.get("_outlier_note"):
        txt.append(f"{col}: {res['_outlier_note']}")
    if res.get("note"):
        txt.append(f"{col}: {res['note']}")
    results["interpretation"].append({"measure": col, "text": " ".join(txt)})


def _summarize(results, plan, report):
    lines = []
    n = None
    if plan.get("group_col"):
        lines.append(f"Design: group comparison on '{plan['group_col']}'.")
    elif plan["task_type"] in ("correlation", "regression"):
        lines.append(f"Design: {plan['task_type']} with target '{plan.get('y_col')}'.")
    else:
        lines.append("Design: descriptive statistics.")
    lines.append(f"Cleaning: {len(report.get('missing', {}))} columns with missing values "
                 f"(reported, not imputed); duplicates removed={report.get('duplicates', {}).get('duplicate_rows', 0)}; "
                 f"outlier columns flagged={len(report.get('outliers', {}))}.")
    for col, t in results["tests"].items():
        if isinstance(t, dict) and t.get("test"):
            lines.append(f"{col}: {t['test']}, p={t.get('p_value')}, "
                         f"significant={t.get('significant')}.")
    if not results["tests"]:
        lines.append("No hypothesis test was applicable; descriptive statistics only.")
    return " ".join(lines)


# --------------------------------------------------------------------------- #
# figures (runtime artifacts; may be binary, written under /app/output)
# --------------------------------------------------------------------------- #
def make_figures(df, plan, output_dir):
    fig_paths = []
    if not HAS_MPL:
        return fig_paths
    out_fig = Path(output_dir) / "figures"
    out_fig.mkdir(parents=True, exist_ok=True)
    group_col = plan.get("group_col")
    measure_cols = plan.get("measure_cols") or []
    try:
        if plan["task_type"] in ("two_group", "multi_group") and group_col and measure_cols:
            c = measure_cols[0]
            plt.figure(figsize=(6, 4))
            data = [pd.to_numeric(df[df[group_col] == g][c], errors="coerce").dropna()
                    for g in sorted(df[group_col].dropna().unique())]
            group_labels = [str(g) for g in sorted(df[group_col].dropna().unique())]
            try:
                plt.boxplot(data, tick_labels=group_labels)
            except TypeError:
                plt.boxplot(data, labels=group_labels)
            plt.title(f"{c} by {group_col}")
            plt.ylabel(c)
            p = out_fig / f"{_safe(c)}_by_{_safe(group_col)}_boxplot.png"
            plt.tight_layout()
            plt.savefig(p, dpi=120)
            plt.close()
            fig_paths.append(str(p))
        elif plan["task_type"] in ("correlation", "regression") and plan.get("x_col") and plan.get("y_col"):
            x, y = plan["x_col"], plan["y_col"]
            plt.figure(figsize=(6, 4))
            plt.scatter(df[x], df[y], alpha=0.6, s=14)
            plt.xlabel(x)
            plt.ylabel(y)
            plt.title(f"{y} vs {x}")
            p = out_fig / f"{_safe(y)}_vs_{_safe(x)}.png"
            plt.tight_layout()
            plt.savefig(p, dpi=120)
            plt.close()
            fig_paths.append(str(p))
    except Exception as exc:  # noqa: BLE001
        fig_paths.append(f"figure_error: {exc}")
    return fig_paths


def _safe(name):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", str(name))


# --------------------------------------------------------------------------- #
# stages 4-5: contract prefill + verification, then write result.json
# --------------------------------------------------------------------------- #
def extract_contract(case, task_text):
    contract = {}
    raw = None
    for key in ("output_contract", "contract", "required_outputs", "outputs", "output_fields"):
        if key in case:
            raw = case[key]
            break
    if isinstance(raw, dict):
        contract = dict(raw)
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                contract[item] = None
            elif isinstance(item, dict):
                for k in ("name", "field", "key", "id"):
                    if item.get(k):
                        contract[str(item[k])] = item.get("description") or item.get("path")
                        break
    # fall back to markers in task.md
    if not contract and task_text:
        for m in re.finditer(r"(?:output_contract|输出字段|字段)[:：\s]*[`\"]?([A-Za-z_][\w.-]*)", task_text):
            contract[m.group(1)] = None
    return contract


def _artifact_map(artifacts, contract):
    """Map contract field names to produced artifact paths (relative to output)."""
    mapping = {}
    def best(key):
        kl = key.lower()
        if any(w in kl for w in ("clean", "清洗", "cleaned", "table", "csv")):
            for a in artifacts:
                if a.endswith("cleaned_data.csv"):
                    return a
        if any(w in kl for w in ("stat", "统计", "result", "结果", "summary", "analysis_json")):
            for a in artifacts:
                if a.endswith("stats_results.json"):
                    return a
        if any(w in kl for w in ("fig", "图", "plot", "chart", "png")):
            for a in artifacts:
                if a.startswith("figures/"):
                    return a
        if any(w in kl for w in ("report", "报告", "interpret", "解释", "md")):
            for a in artifacts:
                if a.endswith("analysis_report.md"):
                    return a
        if any(w in kl for w in ("log", "日志", "change", "记录")):
            for a in artifacts:
                if a.endswith(("run.log", "change_records.jsonl")):
                    return a
        if any(w in kl for w in ("missing", "缺失", "outlier", "异常", "duplicate", "重复", "clean")):
            for a in artifacts:
                if a.endswith("cleaning_report.json"):
                    return a
        for a in artifacts:
            if _safe(key).lower() in a.lower():
                return a
        return None
    for key in contract:
        mapping[key] = best(key)
    return mapping


def _normalize_name(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _contract_values(analysis, conclusion):
    """Build a name->value index for filling statistic-type contract fields."""
    vals = {}
    key, t = _primary_test(analysis)
    if t is not None:
        vals.update({
            "p_value": t.get("p_value"),
            "pvalue": t.get("p_value"),
            "test": t.get("test"),
            "statistical_test": t.get("test"),
            "method": t.get("test"),
            "statistic": t.get("statistic"),
            "df": t.get("df"),
            "degrees_of_freedom": t.get("df"),
            "significant": t.get("significant"),
            "significance": t.get("significant"),
            "mean_diff": t.get("mean_diff"),
            "group_difference": t.get("mean_diff"),
            "difference": t.get("mean_diff"),
            "r_squared": t.get("r_squared"),
            "r2": t.get("r_squared"),
            "slope": t.get("slope"),
            "intercept": t.get("intercept"),
            "slope_ci95": t.get("slope_ci95"),
        })
        es = t.get("effect_size") or {}
        if isinstance(es, dict):
            vals.update({
                "effect_size": es,
                "d": es.get("d"),
                "cohens_d": es.get("d"),
                "hedges_g": es.get("hedges_g"),
                "rank_biserial_r": es.get("rank_biserial_r"),
                "eta_squared": es.get("eta_squared"),
                "omega_squared": es.get("omega_squared"),
                "epsilon_squared": es.get("epsilon_squared"),
                "cramers_v": es.get("cramers_v"),
                "ci": es.get("ci95"),
                "ci95": es.get("ci95"),
                "confidence_interval": es.get("ci95"),
            })
    if conclusion:
        vals.update({
            "conclusion": conclusion,
            "verdict": conclusion.get("verdict"),
            "interpretation": conclusion,
            "practical_significance": conclusion.get("practical_significance"),
            "needs_human_review": conclusion.get("needs_human_review"),
        })
    return vals


def _lookup_contract_value(key, values):
    """Match a contract field name against computed value names; return the
    value or None. Exact match first, then suffix (only for names >=3 chars)
    so 'primary_p_value' resolves to the p_value, but 'statistical_results'
    keeps falling through to its artifact path instead of matching 'statistic'."""
    kn = _normalize_name(key)
    if not kn:
        return None
    for name, val in values.items():
        if kn == _normalize_name(name):
            return val
    for name, val in sorted(values.items(), key=lambda kv: -len(_normalize_name(kv[0]))):
        nn = _normalize_name(name)
        if nn and len(nn) >= 3 and kn.endswith(nn):
            return val
    return None


def write_result(output_dir, case_id, contract, analysis, report, change_records,
                 status, status_reason, artifacts, uncertainties, fig_paths, data_provenance):
    out = {"case_id": case_id, "status": status, "status_reason": status_reason}
    conclusion = analysis.get("conclusion") if isinstance(analysis, dict) else None
    values = _contract_values(analysis, conclusion)
    rel_artifacts = sorted({_rel(a, output_dir) for a in artifacts})
    mapping = _artifact_map(rel_artifacts, contract)
    for key in contract:
        value = _lookup_contract_value(key, values)
        if value is not None:
            out[key] = value
        else:
            path = mapping.get(key)
            out[key] = path
            if path is None:
                uncertainties.append({
                    "item": f"output_contract.{key}",
                    "reason": "no computed value and no produced artifact match this contract field; value left null (never guessed)",
                })
    out["analysis"] = analysis
    out["cleaning"] = report
    if conclusion is not None:
        out["conclusion"] = conclusion
    if isinstance(analysis, dict) and isinstance(analysis.get("data_dictionary"), dict):
        out["data_dictionary"] = analysis["data_dictionary"]
    out["data_provenance"] = data_provenance
    out["figures"] = [_rel(f, output_dir) for f in fig_paths if isinstance(f, str)]
    out["sources"] = rel_artifacts
    out["uncertainty"] = uncertainties
    out["change_records"] = change_records
    return out


def _rel(path, output_dir):
    try:
        return str(Path(path).relative_to(output_dir))
    except ValueError:
        return str(path)


def verify_contract(result, contract, case_id):
    problems = []
    if result.get("case_id") != case_id:
        problems.append("case_id mismatch")
    for key in contract:
        if key not in result:
            problems.append(f"missing contract field {key}")
    if result.get("status") not in ("complete", "partial", "failed"):
        problems.append("status missing or invalid")
    return problems


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if math.isnan(float(o)) else float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--partial", action="store_true", help="write partial result.json immediately and exit")
    args = ap.parse_args()

    input_dir = Path(args.input)
    work_dir = Path(args.work)
    output_dir = Path(args.output)
    for d in (work_dir, output_dir):
        d.mkdir(parents=True, exist_ok=True)

    records = []
    uncertainties = []
    case_id = "unknown"
    status = "partial"
    status_reason = "pipeline did not finish"
    contract = {}

    # partial-first guard
    write_result(output_dir, case_id, {}, {}, {}, records, "partial",
                 "partial result written before pipeline ran; no data loaded yet",
                 [], uncertainties, [], [])
    try:
        case, task_text, task_path = load_case_and_task(input_dir)
        case_id = _case_id(case, input_dir)
        if task_path:
            log_change(records, "read_task", str(task_path),
                       f"case {case_id}: task.md read ({len(task_text)} chars)",
                       "task text loaded", "")
        contract = extract_contract(case, task_text)
        if not contract:
            uncertainties.append({"item": "output_contract",
                                  "reason": "no output_contract found in case.json or task.md; result.json keeps required metadata fields only"})
        data_files = find_data_files(input_dir)
        df, prov = load_dataframe(case, data_files, work_dir)
        if df is None or df.empty:
            status_reason = "no tabular data could be loaded from case.json or /input files"
            result = write_result(output_dir, case_id, contract, {"error": status_reason}, {}, records,
                                  "partial", status_reason, [], uncertainties, [], prov)
            write_json(output_dir / "result.json", result)
            _write_aux(output_dir, records, status_reason)
            print(json.dumps({"status": "partial", "case_id": case_id,
                              "reason": status_reason}, ensure_ascii=False))
            return 0

        for p in prov:
            log_change(records, "load_data", str(p.get("source")),
                       f"case {case_id}: loaded {p.get('n_rows')}x{p.get('n_cols')} table",
                       "data loaded", p.get("source", ""))

        plan = classify(case, task_text, df)
        log_change(records, "classify", "analysis design",
                   f"case {case_id}: task_type={plan['task_type']}",
                   json.dumps(plan, ensure_ascii=False, default=str),
                   "; ".join(plan.get("rationale", [])))

        cleaned, report = repair(df, plan, records, case_id)
        analysis = analyze(cleaned, plan, report, records, case_id)
        units = detect_units(cleaned, task_text)
        analysis["data_dictionary"] = build_data_dictionary(cleaned, plan["column_kinds"], plan, units)
        analysis["conclusion"] = build_conclusion(analysis, plan, report, units, case_id)
        fig_paths = make_figures(cleaned, plan, output_dir)

        # write artifacts
        cleaned.to_csv(output_dir / "cleaned_data.csv", index=False)
        cleaned.to_csv(work_dir / "cleaned_data.csv", index=False)
        write_json(output_dir / "cleaning_report.json", report)
        write_json(output_dir / "stats_results.json", analysis)
        _write_analysis_report(output_dir, case_id, plan, analysis, report, contract)
        artifacts = [output_dir / "cleaned_data.csv", output_dir / "cleaning_report.json",
                     output_dir / "stats_results.json", output_dir / "analysis_report.md",
                     output_dir / "run.log", output_dir / "change_records.jsonl"]
        for f in fig_paths:
            if isinstance(f, str) and Path(f).exists():
                artifacts.append(Path(f))

        problems = []
        status = "complete"
        status_reason = "pipeline completed; all stages returned"
        for c in plan.get("measure_cols", []) + ([plan.get("y_col")] if plan.get("y_col") else []):
            pass  # presence checks are done below
        result = write_result(output_dir, case_id, contract, analysis, report, records,
                              status, status_reason, artifacts, uncertainties, fig_paths, prov)
        problems = verify_contract(result, contract, case_id)
        if problems:
            status = "partial"
            status_reason = "contract verification found gaps: " + "; ".join(problems)
            result["status"] = status
            result["status_reason"] = status_reason
            for p_ in problems:
                uncertainties.append({"item": "verification", "reason": p_})
            result["uncertainty"] = uncertainties
        write_json(output_dir / "result.json", result)
        _write_aux(output_dir, records, status_reason)
        print(json.dumps({"status": status, "case_id": case_id,
                          "task_type": plan["task_type"],
                          "contract_fields": len(contract),
                          "verification_problems": problems}, ensure_ascii=False))
        return 0 if status == "complete" else 2
    except Exception as exc:  # noqa: BLE001
        tb = traceback.format_exc()
        status_reason = f"unhandled error: {exc}"
        log_change(records, "unhandled_error", "pipeline",
                   f"case {case_id}: {tb[:500]}", "failed", "")
        try:
            result = write_result(output_dir, case_id, contract, {}, {}, records,
                                  "failed", status_reason, [], uncertainties, [], [])
            write_json(output_dir / "result.json", result)
        except Exception:  # noqa: BLE001
            pass
        _write_aux(output_dir, records, status_reason)
        print(json.dumps({"status": "failed", "case_id": case_id,
                          "reason": status_reason, "traceback": tb[-2000:]}, ensure_ascii=False))
        return 1


def _write_aux(output_dir, records, status_reason):
    run_log = [f"[{now_iso()}] reproduce.py status: {status_reason}",
               f"[{now_iso()}] change_records entries: {len(records)}"]
    (Path(output_dir) / "run.log").write_text("\n".join(run_log) + "\n", encoding="utf-8")
    (Path(output_dir) / "change_records.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, default=_json_default) for r in records) + "\n",
        encoding="utf-8")


def _write_analysis_report(output_dir, case_id, plan, analysis, report, contract):
    lines = [f"# Statistical analysis report — {case_id}", "",
             f"- Design: {plan['task_type']}",
             f"- Grouping factor: {plan.get('group_col') or 'n/a'}",
             f"- Measures: {plan.get('measure_cols') or 'n/a'}", ""]
    lines.append("## Method-selection rationale")
    for r in plan.get("rationale", []):
        lines.append(f"- {r}")
    lines.append("")
    lines.append("## Cleaning summary")
    lines.append(f"- Missing-value columns: {len(report.get('missing', {}))}")
    lines.append(f"- Duplicate rows removed: {report.get('duplicates', {}).get('duplicate_rows', 0)}")
    lines.append(f"- Outlier columns flagged: {len(report.get('outliers', {}))}")
    lines.append(f"- Zero-variance columns: {report.get('zero_variance', [])}")
    lines.append("")
    lines.append("## Interpretation (auto-generated; verify against task wording)")
    for item in analysis.get("interpretation", []):
        lines.append(f"- {item.get('text', '')}")
    lines.append("")
    lines.append("## Contract fields")
    for k in sorted(contract):
        lines.append(f"- `{k}`")
    dbg = analysis.get("descriptive_by_group")
    if dbg:
        lines.append("")
        lines.append("## Descriptive statistics by group")
        for gname in sorted(dbg):
            for c in sorted(dbg[gname]):
                d = dbg[gname][c]
                ci = d.get("ci95_mean") or {}
                lines.append(
                    f"- {gname} / {c}: n_valid={d.get('n_valid')}, "
                    f"mean={d.get('mean')}, "
                    f"ci95_mean=[{ci.get('low')}, {ci.get('high')}]")
        lines.append("")
        lines.append("The 95% CI is the uncertainty of the estimate, not the range of "
                     "individual observations.")
    (Path(output_dir) / "analysis_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
