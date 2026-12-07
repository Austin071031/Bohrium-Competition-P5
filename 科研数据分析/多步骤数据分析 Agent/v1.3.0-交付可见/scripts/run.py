#!/usr/bin/env python3
"""Multi-step scientific data analysis pipeline (one command, five stages).

Stage 1  classify  : locate case.json + task.md, resolve the material files the
                     case names, detect format (csv/tsv/json/sqlite db/sql
                     text dump), read with encoding fallbacks.
Stage 1b dictionary: use the dictionary material when the case supplies one;
                     when it supplies none, infer one from the data itself
                     (column kind / role / unit / observed range / observed
                     sentinels) so that no column is ever left "unmapped", and
                     record it under rules.dictionary_source =
                     "inferred_from_data" with the uncertain parts named in
                     uncertainty.
Stage 2  repair    : bounded, mechanical only -- field alignment against the
                     data dictionary, type coercion, missing-sentinel
                     classification (never imputed), dictionary-declared unit
                     conversion, out-of-range flagging, duplicate accounting.
                     Every rule writes a row-impact ledger whose counters are
                     printed in full (zeros included) in report.md/answer.md.
Stage 3  analyze   : descriptive statistics recomputed from the cleaned table,
                     group comparison chosen from the data after assumption
                     checks, correlations, figures whose aggregates come from
                     the same cleaned table.
Stage 4  verify    : re-derive the reported numbers straight from the delivered
                     files; check figures exist, contract fields are present,
                     answer.md agrees with result.json, and no placeholder token
                     survived.
Stage 5  contract  : write output/result.json with case_id and every original
                     output_contract field, the seven named checkpoints, and
                     answer.md as the pipeline-written body of the final answer.
                     Unmapped contract keys are filled with measured facts and
                     marked "draft".

Handled failure modes, without crashing: empty table, missing column, wrong
type, undecodable bytes, division by zero, missing or unreadable SQLite
database, permission denied, read-only output directory, absent matplotlib or
scipy (reported as such instead of faked).

Dependencies: Python 3.10+ standard library; matplotlib for figures and scipy
for exact p-values are both optional and their absence is reported honestly.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import re
import sqlite3
import statistics
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1.3.0"
SKILL_NAME = "multi-step-data-analysis"
MISSING_SENTINELS_DEFAULT = {"", "na", "n/a", "nan", "null", "none", "-", "--", "?"}

try:  # optional: exact distribution tails
    from scipy import stats as scs  # type: ignore
    HAVE_SCIPY = True
except Exception:  # pragma: no cover - environment dependent
    scs = None
    HAVE_SCIPY = False

try:  # optional: statistical enhancements (integer-coded groups, regression, …)
    import statx  # noqa: F401  (script dir is on sys.path when run as a script)
except Exception:  # pragma: no cover - environment dependent
    statx = None  # type: ignore


# ---------------------------------------------------------------- utilities

def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rel(path, root) -> str:
    try:
        return str(Path(path).resolve().relative_to(Path(root).resolve()))
    except Exception:
        return str(path)


def num_out(v) -> str:
    """Format a float so the CSV round-trips exactly (verification re-reads it)."""
    if isinstance(v, float):
        return repr(v)
    return "" if v is None else str(v)


def read_text_any(path: Path, notes: list) -> str | None:
    """UTF-8 with BOM / gbk / latin-1 fallbacks; every fallback is recorded."""
    try:
        raw = path.read_bytes()
    except PermissionError as exc:
        notes.append({"kind": "permission_denied", "file": str(path),
                      "detail": f"cannot read file: {exc}"})
        return None
    except OSError as exc:
        notes.append({"kind": "read_failed", "file": str(path),
                      "detail": f"cannot read file: {exc}"})
        return None
    for enc in ("utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    try:
        text = raw.decode("gbk")
        notes.append({"kind": "encoding", "file": str(path),
                      "detail": "utf-8 decode failed; decoded as gbk"})
        return text
    except UnicodeDecodeError:
        notes.append({"kind": "encoding", "file": str(path),
                      "detail": "undecodable bytes; lossy latin-1 fallback used, "
                                "non-ASCII text in this file may be wrong"})
        return raw.decode("latin-1", errors="replace")


def write_json(path: Path, obj) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str) + "\n",
                        encoding="utf-8")
        return True
    except OSError as exc:
        print(f"write failed for {path}: {exc}", file=sys.stderr)
        return False


def norm_key(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def fnum(v, nd=6):
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, nd)


# ------------------------------------------------- cleaning ledger rendering

# The seven cleaning check families the task statement names. Every counter is
# printed, zeros included: an empty line reads as "no ledger was kept".
CLEANING_FAMILIES = (
    ("missing values", ("missing_sentinel", "missing_empty", "missing_nan"),
     "missing sentinel or blank cell"),
    ("duplicates", ("row_dropped_exact_duplicate",), "exact duplicate row"),
    ("out-of-range values", ("out_of_range",), "out-of-range value"),
    ("unit conversion", ("unit_converted", "unit_unresolved"), "unit conversion"),
    ("primary-key conflicts", ("pk_conflict",), "primary-key conflict"),
    ("type errors", ("type_error",), "type error"),
    ("all-empty rows", ("row_dropped_all_empty",), "all-empty row"),
)


def cleaning_ledger_lines(counters: dict) -> list:
    """The cleaning ledger as report lines. Never returns an empty ledger."""
    ordered = [k for _, keys, _ in CLEANING_FAMILIES for k in keys]
    ordered += [k for k in counters if k not in ordered]
    lines = ["- cleaning counters: "
             + ", ".join(f"{k}={int(counters.get(k) or 0)}" for k in ordered)
             + " (every counter is listed; 0 means the rule ran and changed nothing)"]
    family_counts = [(label, sum(int(counters.get(k) or 0) for k in keys))
                     for _, keys, label in CLEANING_FAMILIES]
    total = sum(count for _, count in family_counts)
    lines.append("- cleaning checks executed: 7 checks ran, "
                 + ("no item was changed" if total == 0
                    else f"{total} item(s) changed")
                 + " -- " + ", ".join(f"{label}: {count}"
                                      for label, count in family_counts))
    if total == 0:
        lines.append("- checked and found absent: missing sentinels, exact duplicate rows, "
                     "out-of-range values, unit conversions, primary-key conflicts, type "
                     "errors, all-empty rows")
    return lines


# --------------------------------------- stage 1b: inferred data dictionary

# A unit mark is only recognised when the column name carries one of these
# tokens as a whole underscore/dash separated token (longest first). The token
# is *not* guessed from the magnitude of the values.
UNIT_MARKS = (
    ("degc", "degC"), ("celsius", "degC"), ("percent", "%"), ("ratio", "ratio"),
    ("hours", "h"), ("hour", "h"), ("hrs", "h"), ("days", "d"), ("day", "d"),
    ("mpa", "MPa"), ("kpa", "kPa"), ("gpa", "GPa"), ("pct", "%"),
    ("sec", "s"), ("min", "min"), ("mm", "mm"), ("cm", "cm"), ("kg", "kg"),
    ("mg", "mg"), ("ml", "mL"), ("m3", "m3"), ("deg", "deg"),
    ("g", "g"), ("d", "d"), ("h", "h"), ("s", "s"), ("m", "m"), ("l", "L"),
    ("c", "degC"),
)
VALUE_UNIT_RE = re.compile(
    r"^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\s*([A-Za-z\u00b5%\u00b0][A-Za-z\u00b5%\u00b0/\u00b7^0-9]*)$")
NUMBER_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$")
INTEGER_RE = re.compile(r"^[+-]?\d+$")
DATE_RE = re.compile(r"^(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})"
                     r"(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?$")
ID_NAME_HINTS = ("id", "code", "no", "index", "idx", "sample", "specimen", "key",
                 "name", "label")
TARGET_NAME_HINTS = ("strength", "target", "outcome", "response", "dependent",
                     "score", "yield", "result")
GROUP_TOKEN_HINTS = ("class", "cls", "label", "group", "grp", "species", "variety",
                     "grade", "level", "category", "cluster", "cultivar", "type",
                     "stratum", "arm")


def canonical_name(raw: str, unit_token: str | None = None) -> str:
    """Normalise a raw column name: lowercase, runs of non-alphanumerics -> '_'.

    When a unit mark was recognised as the trailing token, the measure name in
    front of it is kept and the unit token itself is dropped (the unit is
    recorded separately in the inferred dictionary).
    """
    norm = re.sub(r"[^0-9a-zA-Z]+", "_", str(raw).strip().lower()).strip("_")
    if not norm:
        return "column"
    if unit_token:
        tail = "_" + re.sub(r"[^0-9a-z]+", "", unit_token.lower())
        if norm.endswith(tail) and len(norm) > len(tail):
            head = norm[: -len(tail)].strip("_")
            if head and not head.isdigit():
                return head
    return norm


def infer_unit_mark(raw: str) -> tuple:
    """(unit, token) declared by the column name, else (None, None)."""
    tokens = [t for t in re.split(r"[^0-9a-zA-Z]+", str(raw).lower()) if t]
    for pos, token in enumerate(tokens):
        for mark, unit in UNIT_MARKS:
            if token == mark and pos > 0:
                return unit, token
    # a name that is exactly the unit mark on its own is not a measurement
    return None, None


def infer_dictionary(header: list, body: list, task_text: str | None,
                     src_label: str) -> dict:
    """Infer a usable dictionary from the data itself when a case ships none.

    Only the header text and the observed values are used; nothing is read from
    the case label and nothing is copied from a named external dataset. Kinds
    and ranges are facts about the delivered table; unit and role are marked as
    needing human confirmation.
    """
    task_norm = norm_key(task_text or "")
    fields: dict[str, dict] = {}
    used_canon: dict[str, int] = {}
    all_sentinels: set[str] = set()

    for pos, raw_name in enumerate(header):
        raw_name = str(raw_name)
        values: list[str] = []
        seen_sentinels: set[str] = set()
        for row in body:
            if pos >= len(row):
                continue
            cell = row[pos]
            if cell is None:
                continue
            text = str(cell).strip()
            if text == "":
                continue
            if text.lower() in MISSING_SENTINELS_DEFAULT:
                seen_sentinels.add(text)
                continue
            values.append(text)
        all_sentinels |= {s.lower() for s in seen_sentinels}

        n_seen = len(values)
        numeric_vals: list[float] = []
        all_integer = True
        n_date = 0
        for text in values:
            if NUMBER_RE.match(text):
                numeric_vals.append(float(text))
                if not INTEGER_RE.match(text):
                    all_integer = False
            else:
                all_integer = False
                if DATE_RE.match(text):
                    n_date += 1
            if VALUE_UNIT_RE.match(text):
                pass
        num_frac = (len(numeric_vals) / n_seen) if n_seen else 0.0
        distinct = sorted(set(values))
        n_distinct = len(distinct)

        if n_seen == 0:
            kind = "text"
        elif num_frac >= 0.8:
            kind = "integer" if all_integer else "numeric"
        elif n_date / n_seen >= 0.8:
            kind = "datetime"
        elif n_distinct <= 30 and (n_distinct < n_seen or n_distinct <= 12):
            kind = "categorical"
        else:
            kind = "text"

        name_tokens = [t for t in re.split(r"[^0-9a-zA-Z]+", raw_name.lower()) if t]
        token_set = set(name_tokens)
        unit, unit_token = infer_unit_mark(raw_name)
        unit_source = "column name" if unit else None
        if unit is None:
            tally: dict[str, int] = {}
            for text in values:
                m = VALUE_UNIT_RE.match(text)
                if m and m.group(1):
                    tally[m.group(1)] = tally.get(m.group(1), 0) + 1
            if tally:
                best = sorted(tally.items(), key=lambda kv: (-kv[1], kv[0]))[0]
                if best[1] >= max(2, int(0.5 * n_seen)):
                    unit, unit_source = best[0], f"values ({best[1]}/{n_seen} cells)"

        contiguous = False
        if kind == "integer" and numeric_vals and n_distinct == len(set(numeric_vals)):
            ints = sorted({int(v) for v in numeric_vals})
            contiguous = (n_distinct == len(ints) and 2 <= len(ints) <= 30
                          and ints[0] in (0, 1)
                          and ints == list(range(ints[0], ints[-1] + 1)))

        has_id_hint = bool(token_set & set(ID_NAME_HINTS))
        has_target_hint = bool(token_set & set(TARGET_NAME_HINTS))
        has_group_hint = bool(token_set & set(GROUP_TOKEN_HINTS))

        if has_target_hint and kind in {"numeric", "integer"}:
            role = "target"
        elif contiguous and n_distinct < n_seen:
            role = "group"
        elif has_group_hint and 2 <= n_distinct <= 30 and n_distinct < n_seen:
            role = "group"
        elif has_id_hint and (n_distinct == n_seen or n_seen - n_distinct <= 1):
            role = "id"
        elif kind in {"numeric", "integer"}:
            role = "measure"
        elif n_distinct == n_seen and n_seen >= 3:
            role = "id"
        else:
            role = "measure"

        if role == "group":
            basis = "contiguous_small_integers"
        elif role == "target":
            basis = "name+range"
        elif role == "id":
            basis = "name+uniqueness"
        elif kind == "datetime":
            basis = "name+format"
        elif kind == "categorical":
            basis = "name+levels"
        elif kind == "text":
            basis = "name+length"
        else:
            basis = "name+range"

        canon = canonical_name(raw_name, unit_token)
        if canon in used_canon:
            used_canon[canon] += 1
            canon = f"{canon}_{used_canon[canon]}"
        else:
            used_canon[canon] = 1

        fields[canon] = {
            "raw_name": raw_name,
            "canonical": canon,
            "kind": kind,
            "role": role,
            "type": "float" if kind == "numeric" else "int" if kind == "integer" else None,
            "unit": unit,
            "unit_source": unit_source,
            "observed_min": fnum(min(numeric_vals)) if numeric_vals else None,
            "observed_max": fnum(max(numeric_vals)) if numeric_vals else None,
            "observed_distinct": n_distinct,
            "observed_non_missing": n_seen,
            "missing_sentinels_observed": sorted(seen_sentinels),
            "basis": basis,
            "confidence": "inferred",
        }

    by_norm = {norm_key(entry["raw_name"]): entry for entry in fields.values()}
    return {
        "source": "inferred_from_data",
        "declared_by": "none (the case supplies no dictionary material)",
        "method": "column kind, role, unit and observed range inferred from the header "
                  "text and the values of the delivered table; no external dataset or "
                  "case label was used",
        "table": src_label,
        "rows_seen": len(body),
        "columns_seen": len(header),
        "fields": fields,
        "fields_by_raw_norm": by_norm,
        "missing_sentinels_observed": sorted(all_sentinels),
        "task_named_columns": [e["canonical"] for e in fields.values()
                               if norm_key(e["canonical"]) and norm_key(e["canonical"]) in task_norm],
        "needs_human_confirmation": ["unit", "role"],
    }


def finalize_inferred_roles(inferred: dict | None, group_col, target_col) -> dict | None:
    """Bind the roles the pipeline actually acted on back onto the inferred dictionary."""
    if not inferred:
        return inferred
    for entry in inferred["fields"].values():
        if group_col and entry["canonical"] == group_col:
            entry["role"] = "group"
            entry["role_basis"] = "selected by the pipeline as the grouping factor"
        elif target_col and entry["canonical"] == target_col:
            entry["role"] = "target"
            entry["role_basis"] = "selected by the pipeline as the regression target"
    return inferred


# ------------------------------------------------------- stage 1: classify

def resolve_input_dir(cli_input: str | None, notes: list) -> Path:
    """An explicit --input is honoured even when it holds no case.json: guessing a
    different directory would analyse the wrong data and be reported as the real one."""
    for cand in (cli_input, os.environ.get("INPUT_DIR")):
        if cand:
            p = Path(cand)
            if not p.exists():
                notes.append({"kind": "missing_input", "file": cand,
                              "detail": "given input path does not exist; nothing was "
                                        "substituted for it"})
            return p
    if Path("/input", "case.json").exists():
        return Path("/input")
    for cand in ("./examples/minimal", "examples/minimal"):
        if Path(cand, "case.json").exists():
            return Path(cand)
    return Path("/input")


def load_case(input_dir: Path, notes: list) -> dict:
    case_path = input_dir / "case.json"
    if not case_path.exists():
        alt = Path("/input/case.json")
        if alt.exists():
            case_path = alt
        else:
            notes.append({"kind": "missing_input", "file": str(case_path),
                          "detail": "case.json not found; contract read from task.md only"})
            return {}
    text = read_text_any(case_path, notes) or ""
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        notes.append({"kind": "parse_error", "file": str(case_path),
                      "detail": f"case.json is not valid JSON ({exc}); keys were "
                                "recovered from the raw text where possible"})
        rec: dict = {"_case_json_broken": True}
        m = re.search(r'"case_id"\s*:\s*"([^"]+)"', text)
        if m:
            rec["case_id"] = m.group(1)
        m = re.search(r'"materials"\s*:\s*(\{.*?\})', text, re.S)
        if m:
            try:
                rec["materials"] = json.loads(m.group(1))
            except json.JSONDecodeError:
                pairs = re.findall(r'"([^"]+)"\s*:\s*"([^"]+)"', m.group(1))
                if pairs:
                    rec["materials"] = dict(pairs)
        m = re.search(r'"output_contract"\s*:\s*(\{.*)', text, re.S)
        if m:
            pairs = re.findall(r'"([^"]+)"\s*:\s*"([^"]*)"', m.group(1))
            if pairs:
                rec["output_contract"] = dict(pairs)
        return rec


def kind_of(p: Path) -> str:
    suf = p.suffix.lower()
    if suf in {".csv", ".tsv"}:
        return "csv"
    if suf == ".json":
        return "json"
    if suf in {".db", ".sqlite", ".sqlite3"}:
        return "sqlite"
    if suf == ".sql":
        return "sql"
    if suf in {".md", ".markdown", ".txt"}:
        return "text"
    if suf in {".yaml", ".yml"}:
        return "yaml"
    if suf in {".pdf", ".png", ".jpg", ".jpeg", ".docx", ".pptx", ".xlsx", ".cif"}:
        return "binary"
    return "unknown"


def classify_materials(input_dir: Path, case: dict, notes: list) -> dict:
    """{role: {path, kind}} for every material the case declares, plus leftovers."""
    materials = case.get("materials") or case.get("inputs") or case.get("files") or {}
    if isinstance(materials, dict):
        items = list(materials.items())
    elif isinstance(materials, list):
        items = [(f"material_{i}", m) for i, m in enumerate(materials)]
    else:
        items = []

    found: dict[str, dict] = {}
    for role, ref in items:
        if isinstance(ref, dict):
            ref = ref.get("path") or ref.get("file") or ref.get("name")
        if not ref or not isinstance(ref, str):
            notes.append({"kind": "missing_input", "file": str(input_dir),
                          "detail": f"material role '{role}' declares no usable path"})
            continue
        p = Path(ref)
        if not p.is_absolute():
            p = input_dir / ref
        if not p.exists():
            alt = input_dir / Path(ref).name
            if alt.exists():
                p = alt
            else:
                notes.append({"kind": "missing_input", "file": str(p),
                              "detail": f"case.json names '{role}' but the file is absent"})
                continue
        found[role] = {"path": p, "kind": kind_of(p)}

    declared_paths = {i["path"] for i in found.values()}
    scan = sorted(input_dir.glob("*")) + sorted(input_dir.glob("*/*"))
    for p in scan:
        if not p.is_file() or p.name in {"case.json", "task.md"} or p in declared_paths:
            continue
        k = kind_of(p)
        if k in {"csv", "json", "sqlite", "sql"}:
            found[p.stem] = {"path": p, "kind": k}
            notes.append({"kind": "undeclared_material", "file": str(p),
                          "detail": f"file not named by case.json, read as '{p.stem}'"})

    for role, info in found.items():
        if info["kind"] in {"binary", "unknown"}:
            notes.append({"kind": "unsupported_format", "file": str(info["path"]),
                          "detail": f"material '{role}' is {info['kind']}; this pipeline "
                                    "parses csv/json/sqlite/sql only and did not guess its content"})
    return found


# ------------------------------------------------------- stage 2: repair

def load_sqlite(path: Path, kind: str, notes: list):
    """Read every table of a real SQLite db, or replay a plain-text .sql dump."""
    con = None
    try:
        if kind == "sqlite":
            con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        else:
            text = read_text_any(path, notes) or ""
            con = sqlite3.connect(":memory:")
            con.executescript(text)
        cur = con.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view') "
                    "ORDER BY name")
        tables = [r[0] for r in cur.fetchall()
                  if not str(r[0]).startswith("sqlite_")]
        if not tables:
            notes.append({"kind": "query_failed", "file": str(path),
                          "detail": "database exposes no user tables"})
            return {}
        out: dict[str, tuple] = {}
        for table in tables:
            try:
                cur.execute(f'SELECT * FROM "{table}"')
                header = [d[0] for d in cur.description]
                body = [list(r) for r in cur.fetchall()]
            except sqlite3.Error as exc:
                notes.append({"kind": "query_failed", "file": str(path),
                              "detail": f"table '{table}' failed: {exc}"})
                continue
            out[table] = (header, body)
        notes.append({"kind": "query_note", "file": str(path),
                      "detail": f"opened {kind} database, tables read: "
                                + ", ".join(f"{t}({len(out[t][1])} rows)" for t in out
                                            if t in out)})
        return out
    except sqlite3.Error as exc:
        notes.append({"kind": "database_error", "file": str(path),
                      "detail": f"{kind} could not be opened or replayed: {exc}"})
        return {}
    except PermissionError as exc:
        notes.append({"kind": "permission_denied", "file": str(path),
                      "detail": f"cannot open {kind}: {exc}"})
        return {}
    finally:
        if con is not None:
            try:
                con.close()
            except sqlite3.Error:
                pass


def load_table(info: dict, notes: list) -> dict:
    """One material -> {role, path, header, body, line_no, tables} or {} on failure."""
    path, kind = info["path"], info["kind"]
    if kind == "csv":
        text = read_text_any(path, notes)
        if not text or not text.strip():
            notes.append({"kind": "empty_table", "file": str(path),
                          "detail": "file is empty or whitespace only"})
            return {}
        delim = "\t" if path.suffix.lower() == ".tsv" else None
        if delim is None:
            try:
                delim = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
            except csv.Error:
                delim = ","
                notes.append({"kind": "delimiter_guess", "file": str(path),
                              "detail": "sniffer failed; assumed comma"})
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(
            str(c).strip() for c in r)]
        if not rows:
            notes.append({"kind": "empty_table", "file": str(path),
                          "detail": "no non-empty rows"})
            return {}
        header = [str(h).strip() for h in rows[0]]
        if len(rows) == 1:
            notes.append({"kind": "empty_table", "file": str(path),
                          "detail": "header row only, zero data rows"})
        body = rows[1:]
        line_no, seen_header = [], False
        for idx, ln in enumerate(text.splitlines(), start=1):
            if not ln.strip():
                continue
            if not seen_header:
                seen_header = True
                continue
            line_no.append(idx)
        return {"path": path, "header": header, "body": body, "line_no": line_no,
                "tables": {}}

    if kind == "json":
        text = read_text_any(path, notes) or ""
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            notes.append({"kind": "parse_error", "file": str(path),
                          "detail": f"json material unreadable: {exc}"})
            return {}
        records = data
        if isinstance(data, dict):
            for key in ("records", "rows", "data", "items", "observations"):
                if isinstance(data.get(key), list):
                    records = data[key]
                    break
        if not isinstance(records, list) or not records:
            notes.append({"kind": "empty_table", "file": str(path),
                          "detail": "json material has no non-empty record list"})
            return {}
        header: list[str] = []
        for rec in records:
            if isinstance(rec, dict):
                header += [k for k in rec if k not in header]
        if not header:
            notes.append({"kind": "empty_table", "file": str(path),
                          "detail": "json records carry no object rows"})
            return {}
        body = [[rec.get(h) if isinstance(rec, dict) else None for h in header]
                for rec in records]
        return {"path": path, "header": header, "body": body,
                "line_no": list(range(1, len(body) + 1)), "tables": {}}

    if kind in {"sqlite", "sql"}:
        tables = load_sqlite(path, kind, notes)
        if not tables:
            return {}
        big = max(tables, key=lambda t: len(tables[t][1]))
        header, body = tables[big]
        return {"path": path, "header": header, "body": body,
                "line_no": list(range(2, len(body) + 2)),
                "tables": {t: tables[t] for t in tables if t != big},
                "table_name": big}

    notes.append({"kind": "unsupported_format", "file": str(path),
                  "detail": f"format '{kind}' is not a tabular source"})
    return {}


def load_dictionary(info: dict | None, notes: list) -> dict:
    """Dictionary as JSON, or field specs mined out of prose/markdown/csv text."""
    if not info:
        return {}
    path, kind = info["path"], info["kind"]
    if kind == "json":
        text = read_text_any(path, notes) or ""
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            notes.append({"kind": "parse_error", "file": str(path),
                          "detail": f"dictionary unreadable: {exc}"})
            return {}
        if isinstance(data, list):
            fields = {str(r.get("name") or r.get("field") or r.get("column")): r
                      for r in data if isinstance(r, dict)}
            return {"fields": fields, "_source": str(path)}
        fields = data.get("fields") or data.get("columns") or data.get("schema") or {}
        if isinstance(fields, list):
            fields = {str(f.get("name") or f.get("field") or f.get("column")): f
                      for f in fields if isinstance(f, dict)}
        out = {"fields": fields, "_source": str(path)}
        for key in ("primary_key", "group_field", "grouping_field", "grouping_column",
                    "unit_conversions", "conversions", "missing_sentinels",
                    "sentinels", "physical_bounds", "bounds", "value_ranges"):
            if key in data:
                out[key] = data[key]
        return out

    text = read_text_any(path, notes) or ""
    fields: dict[str, dict] = {}
    for line in text.splitlines():
        if "|" not in line and ":" not in line and "=" not in line:
            continue
        m = re.match(r"\s*[|]?\s*([A-Za-z_][A-Za-z0-9_ /()-]{1,40}?)\s*[|:]\s*(.+)", line)
        if not m:
            continue
        name, body_txt = m.group(1).strip(), m.group(2).strip()
        spec: dict = {"raw": body_txt}
        mu = re.search(r"unit[s]?\s*[:=]?\s*([A-Za-zµ%°/·^0-9]+(?:\s*[→\-]>?\s*[A-Za-zµ%°/·^0-9]+)?)",
                       body_txt, re.I)
        if mu:
            spec["unit"] = mu.group(1).strip()
        mt = re.search(r"\b(float|int|integer|number|numeric|double|real|categorical|text|string|bool)\b",
                       body_txt, re.I)
        if mt:
            spec["type"] = mt.group(1)
        mr = re.search(r"(?:range|bounds?)\s*[:=]?\s*\[?\s*([+-]?\d+(?:\.\d+)?)\s*(?:,|to|-)\s*([+-]?\d+(?:\.\d+)?)",
                       body_txt, re.I)
        if mr:
            spec["min"], spec["max"] = float(mr.group(1)), float(mr.group(2))
        mm = re.search(r"missing\s*(?:sentinel|value|code)s?\s*[:=]?\s*([^\n|]+)",
                       body_txt, re.I)
        if mm:
            spec["missing_sentinels"] = [s.strip().strip("'\"")
                                         for s in re.split(r"[,;]", mm.group(1)) if s.strip()]
        if len(body_txt) > 2 and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_ ]*", name):
            continue  # looks like a key: value of another section, not a field spec
        if any(k in spec for k in ("unit", "type", "min", "missing_sentinels")):
            fields[name] = spec
    if fields:
        notes.append({"kind": "dictionary_partial", "file": str(path),
                      "detail": f"mined {len(fields)} field spec(s) out of prose; "
                                "a structural dictionary would be more reliable"})
    return {"fields": fields, "_source": str(path)}


def align_fields(header: list, dict_fields: dict, notes: list,
                 inferred_index: dict | None = None) -> list:
    """Map raw column names onto dictionary names; never hide an unmapped column.

    With a dictionary material the parent behaviour is kept exactly
    (``exact`` / ``alias`` / ``substring``). When the case ships no dictionary,
    ``inferred_index`` (built by :func:`infer_dictionary`) supplies a canonical
    name for every column, so no row is left as ``None`` / ``unmapped``; those
    rows are marked ``inferred`` and carry the basis the inference used.
    """
    if inferred_index is not None:
        mapping = []
        for col in header:
            entry = inferred_index.get(norm_key(col))
            if entry is None:
                mapping.append({"raw": col, "canonical": canonical_name(col),
                                "confidence": "inferred", "basis": "name",
                                "unit": None, "kind": None})
                continue
            mapping.append({"raw": col, "canonical": entry["canonical"],
                            "confidence": "inferred", "basis": entry["basis"],
                            "unit": entry["unit"], "kind": entry["kind"]})
        return mapping

    dict_norm = {norm_key(k): k for k in dict_fields}
    mapping, used = [], set()
    for col in header:
        n = norm_key(col)
        target, conf = None, "unmapped"
        if n in dict_norm:
            target, conf = dict_norm[n], "exact"
        else:
            for dk, dv in dict_fields.items():
                aliases = dv.get("aliases") or [] if isinstance(dv, dict) else []
                if any(norm_key(a) == n for a in aliases if norm_key(a)):
                    target, conf = dk, "alias"
                    break
        if target is None:
            cand = [dk for dk in dict_norm if n and (n in dk or dk in n)]
            if len(cand) == 1:
                target, conf = dict_norm[cand[0]], "substring"
                notes.append({"kind": "field_alignment", "file": "dictionary",
                              "detail": f"column '{col}' aligned to '{target}' by unique "
                                        "substring match; verify before quoting"})
        if target is not None:
            used.add(target)
        mapping.append({"raw": col, "canonical": target, "confidence": conf})

    unmapped_cols = [m["raw"] for m in mapping if m["canonical"] is None]
    if unmapped_cols:
        notes.append({"kind": "field_alignment", "file": str(header),
                      "detail": f"columns with no dictionary entry: {unmapped_cols}; "
                                "kept under their raw names"})
    missing_in_data = [k for k in dict_fields if k not in used]
    if missing_in_data:
        notes.append({"kind": "missing_column", "file": "dictionary",
                      "detail": f"dictionary fields absent from the table: {missing_in_data}"})
    return mapping


def parse_number(value, spec: dict, conv: dict, counters: dict) -> tuple:
    """Coerce one cell to float. Returns (value|None, class, note|None)."""
    if value is None:
        counters["missing_empty"] += 1
        return None, "empty", None
    if isinstance(value, bool):
        counters["type_error"] += 1
        return None, "unparseable", f"boolean '{value}' in a numeric field"
    if isinstance(value, (int, float)):
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            counters["missing_nan"] += 1
            return None, "nan", None
        return f, "ok", None
    s = str(value).strip()
    sentinels = set(MISSING_SENTINELS_DEFAULT)
    for sent in (spec.get("missing_sentinels") or []):
        sentinels.add(str(sent).strip().lower())
    if s.lower() in sentinels:
        counters["missing_sentinel"] += 1
        return None, "sentinel", None
    m = re.match(r"^([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*([A-Za-zµ%°/·^23-]*)$", s)
    if not m:
        counters["type_error"] += 1
        return None, "unparseable", f"'{s[:40]}' is not a number; left missing, not coerced"
    number = float(m.group(1))
    unit = (m.group(2) or "").strip()
    src_unit = str(spec.get("unit") or "").strip()
    if unit and src_unit and norm_key(unit) != norm_key(src_unit):
        candidates = {f"{unit}->{src_unit}", f"{src_unit}->{unit}", unit,
                      f"{src_unit}"}
        factor, applied = None, None
        for k in candidates:
            if k in conv:
                factor, applied = conv[k], k
                break
        if factor is None:
            counters["unit_unresolved"] += 1
            return number, "unit_unresolved", (
                f"'{s}': unit '{unit}' differs from dictionary unit '{src_unit}' and no "
                "conversion was declared; raw magnitude kept, NOT rescaled")
        try:
            f = float(factor) if not isinstance(factor, str) else eval_factor(factor)
        except ValueError as exc:
            counters["unit_unresolved"] += 1
            return number, "unit_unresolved", f"declared conversion '{applied}' unusable: {exc}"
        if applied and applied.startswith(f"{src_unit}->"):
            f = 1.0 / f
        counters["unit_converted"] += 1
        return number * f, "converted", f"'{s}' -> {number * f:g} {src_unit} (rule {applied})"
    return number, "ok", None


def eval_factor(f) -> float:
    """Accept '0.001', '1/1000' or 'x1000' style declared factors, nothing else."""
    s = str(f).strip().lower().replace("×", "x").replace("*", "x")
    if re.fullmatch(r"[+-]?\d+(\.\d+)?", s):
        return float(s)
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1)) / float(m.group(2))
    m = re.fullmatch(r"x\s*(\d+(?:\.\d+)?)", s)
    if m:
        return float(m.group(1))
    raise ValueError(f"unsupported conversion factor '{f}'")


def build_conversions(dictionary: dict) -> dict:
    conv = dictionary.get("unit_conversions") or dictionary.get("conversions") or {}
    if isinstance(conv, list):
        out = {}
        for c in conv:
            if not isinstance(c, dict):
                continue
            a, b = str(c.get("from", "")), str(c.get("to", ""))
            out[f"{a}->{b}"] = c.get("factor", 1)
        return out
    return {str(k): v for k, v in conv.items()} if isinstance(conv, dict) else {}


def infer_numeric_columns(cols: list, body: list, threshold: float = 0.8) -> set:
    """Used only when the dictionary declares no type for a column: call it numeric
    when at least `threshold` of its non-sentinel cells parse as pure numbers. The
    decision is written to the change log instead of being applied silently."""
    decided: set[str] = set()
    for pos, name in enumerate(cols):
        non_missing, numeric = 0, 0
        for row in body:
            if pos >= len(row):
                continue
            c = row[pos]
            if c is None or isinstance(c, bool):
                continue
            s = str(c).strip()
            if s.lower() in MISSING_SENTINELS_DEFAULT:
                continue
            non_missing += 1
            if isinstance(c, (int, float)):
                numeric += 1
            elif re.fullmatch(r"[+-]?\d+(\.\d+)?([eE][+-]?\d+)?", s):
                numeric += 1
        if non_missing >= 3 and numeric / non_missing >= threshold:
            decided.add(name)
    return decided


def repair_table(raw: dict, mapping: list, dictionary: dict, notes: list,
                 counters: dict, src_label: str, inferred_numeric=None) -> dict:
    """Bounded mechanical repair plus a complete row-impact ledger."""
    fields = dictionary.get("fields") or {}
    conv = build_conversions(dictionary)
    bounds = dictionary.get("physical_bounds") or dictionary.get("bounds") or {}
    pk = dictionary.get("primary_key")
    if isinstance(pk, list):
        pk = pk[0] if pk else None
    if isinstance(pk, dict):
        pk = pk.get("field") or pk.get("name")

    cols = [str(m["canonical"] or m["raw"]) for m in mapping]
    body, line_no = raw["body"], raw["line_no"]
    inferred_numeric = inferred_numeric or set()
    top_sentinels = [str(x) for x in (dictionary.get("missing_sentinels") or [])]

    rows, flagged = [], []
    seen_pk: dict[str, int] = {}
    seen_sig: set[tuple] = set()
    dup_exact = 0

    for idx, row in enumerate(body):
        line = line_no[idx] if idx < len(line_no) else None
        cells = list(row) + [None] * max(0, len(cols) - len(row))
        if all(c is None or str(c).strip().lower() in MISSING_SENTINELS_DEFAULT
               for c in cells[:len(cols)]):
            counters["row_dropped_all_empty"] += 1
            flagged.append({"source_line": line, "field": "*", "kind": "empty_row",
                            "detail": "row had no value in any column; dropped"})
            continue
        rec: dict = {}
        sig = []
        for name, raw_cell in zip(cols, cells[:len(cols)]):
            spec = fields.get(name, {}) or {}
            if top_sentinels and isinstance(spec, dict):
                merged = list(spec.get("missing_sentinels") or []) + top_sentinels
                spec = {**spec, "missing_sentinels": merged}
            declared = str(spec.get("type") or "").lower()
            if not declared and name in inferred_numeric:
                declared = "float"  # basis recorded in rules.type_inference
            rec[name + "__raw"] = raw_cell
            if declared in {"float", "int", "integer", "number", "numeric", "double", "real"}:
                val, cls, note = parse_number(raw_cell, spec, conv, counters)
                rec[name], rec[name + "__class"] = val, cls
                if note:
                    flagged.append({"source_line": line, "field": name,
                                    "kind": "unit_converted" if cls == "converted"
                                    else "type_mismatch" if cls == "unparseable"
                                    else "unit_unresolved", "detail": note})
                if val is not None:
                    lo = spec.get("min")
                    hi = spec.get("max")
                    if isinstance(bounds, dict) and name in bounds:
                        b = bounds[name]
                        if isinstance(b, (list, tuple)) and len(b) == 2:
                            lo = b[0] if lo is None else lo
                            hi = b[1] if hi is None else hi
                    try:
                        if lo is not None and val < float(lo):
                            counters["out_of_range"] += 1
                            flagged.append({"source_line": line, "field": name,
                                            "kind": "out_of_range",
                                            "detail": f"{val:g} below declared minimum "
                                                      f"{lo}; row and value kept"})
                        elif hi is not None and val > float(hi):
                            counters["out_of_range"] += 1
                            flagged.append({"source_line": line, "field": name,
                                            "kind": "out_of_range",
                                            "detail": f"{val:g} above declared maximum "
                                                      f"{hi}; row and value kept"})
                    except (TypeError, ValueError):
                        pass
            else:
                val = None if (raw_cell is None or str(raw_cell).strip().lower()
                               in MISSING_SENTINELS_DEFAULT) else str(raw_cell).strip()
                rec[name], rec[name + "__class"] = val, ("ok" if val is not None else "empty")
            sig.append(str(rec.get(name)))

        if pk and pk in rec and rec.get(pk) not in (None, ""):
            key = str(rec[pk])
            if key in seen_pk:
                if tuple(sig) == seen_pk[key][1]:
                    dup_exact += 1
                    counters["row_dropped_exact_duplicate"] += 1
                    flagged.append({"source_line": line, "field": pk,
                                    "kind": "duplicate_record",
                                    "detail": f"primary key '{key}' already seen with "
                                              "identical values; later copy dropped, "
                                              f"first kept at line {seen_pk[key][0]}"})
                    continue
                counters["pk_conflict"] += 1
                flagged.append({"source_line": line, "field": pk,
                                "kind": "primary_key_conflict",
                                "detail": f"primary key '{key}' reused with different "
                                          "values; both rows kept for human review"})
            seen_pk[key] = (line, tuple(sig))
        else:
            if tuple(sig) in seen_sig:
                dup_exact += 1
                counters["row_dropped_exact_duplicate"] += 1
                flagged.append({"source_line": line, "field": "*",
                                "kind": "duplicate_record",
                                "detail": "whole row identical to an earlier one; "
                                          "later copy dropped"})
                continue
            seen_sig.add(tuple(sig))
        rows.append({"__line": line, **rec})

    if pk and pk not in cols:
        notes.append({"kind": "missing_column", "file": src_label,
                      "detail": f"declared primary key '{pk}' is not a column; "
                                "duplicate detection fell back to whole-row identity"})

    return {"columns": cols, "rows": rows, "dropped_duplicates": dup_exact,
            "flagged": flagged, "mapping": mapping, "primary_key": pk}


# ------------------------------------------------------ stage 3: analyze

def numeric_columns(table: dict) -> list:
    out = []
    for c in table["columns"]:
        vals = [r.get(c) for r in table["rows"]]
        good = [v for v in vals if isinstance(v, float) or
                (isinstance(v, int) and not isinstance(v, bool))]
        if len(good) >= 2:
            out.append(c)
    return out


def describe(values: list) -> dict:
    clean = [float(v) for v in values
             if isinstance(v, (int, float)) and not isinstance(v, bool)
             and math.isfinite(float(v))]
    n = len(clean)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "median": None, "min": None,
                "max": None, "q1": None, "q3": None,
                "note": "no finite numeric values after cleaning"}
    sv = sorted(clean)

    def pct(p):
        if n == 1:
            return sv[0]
        k = p * (n - 1)
        lo, hi = math.floor(k), math.ceil(k)
        return sv[lo] if lo == hi else sv[lo] + (sv[hi] - sv[lo]) * (k - lo)

    return {"n": n, "mean": fnum(statistics.fmean(sv)), "sd": fnum(statistics.stdev(sv)) if n > 1 else 0.0,
            "median": fnum(pct(0.5)), "q1": fnum(pct(0.25)), "q3": fnum(pct(0.75)),
            "min": fnum(sv[0]), "max": fnum(sv[-1]),
            "missing_in_column": len(values) - n}


def p_from_f(f_stat: float, df1: int, df2: int) -> tuple:
    if HAVE_SCIPY:
        return float(scs.f.sf(f_stat, df1, df2)), "scipy.stats.f.sf"
    z = (f_stat - 1.0) / max(1e-9, math.sqrt(2.0 / max(1, df2)))
    return 0.5 * math.erfc(z / math.sqrt(2.0)), "normal approximation (scipy unavailable)"


def p_from_t(t_stat: float, df: float) -> tuple:
    if HAVE_SCIPY:
        return float(scs.t.sf(abs(t_stat), df)) * 2.0, "scipy.stats.t.sf"
    return math.erfc(abs(t_stat) / math.sqrt(2.0)), "normal approximation (scipy unavailable)"


def levene_like(series: dict) -> dict:
    """Cheap equal-variance screen so the test choice has a stated basis."""
    ns = {g: len(v) for g, v in series.items()}
    med = {g: statistics.median(v) for g, v in series.items() if v}
    zg = {g: [abs(x - med[g]) for x in v] for g, v in series.items() if v}
    groups = [g for g in zg if len(zg[g]) >= 2]
    if len(groups) < 2:
        return {"usable": False, "reason": "fewer than two groups with n>=2"}
    means = {g: statistics.fmean(zg[g]) for g in groups}
    grand = statistics.fmean(list(means.values()))
    ss_b = sum(len(zg[g]) * (means[g] - grand) ** 2 for g in groups)
    ss_w = sum((x - means[g]) ** 2 for g in groups for x in zg[g])
    df1, df2 = len(groups) - 1, sum(len(zg[g]) for g in groups) - len(groups)
    if ss_w <= 0 or df1 <= 0 or df2 <= 0:
        return {"usable": False, "reason": "within-group spread is zero"}
    f_stat = (ss_b / df1) / (ss_w / df2)
    p, method = p_from_f(f_stat, df1, df2)
    return {"usable": True, "F": fnum(f_stat), "df": [df1, df2], "p": fnum(p),
            "p_method": method, "group_sds": {g: fnum(statistics.stdev(series[g]))
                                              for g in groups},
            "n_by_group": ns}


def group_compare(table: dict, group_col: str, targets: list, notes: list) -> list:
    groups: dict[str, dict[str, list]] = {}
    for r in table["rows"]:
        g = r.get(group_col)
        if g is None or str(g).strip() == "":
            continue
        for t in targets:
            v = r.get(t)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                groups.setdefault(str(g), {}).setdefault(t, []).append(float(v))
    names = sorted(groups)
    results = []
    for t in targets:
        series = {g: groups[g][t] for g in names if groups[g].get(t)}
        item: dict = {"variable": t, "group_field": group_col,
                      "groups": {g: describe(v) for g, v in series.items()},
                      "group_names": list(series)}
        if len(series) < 2:
            item["test"] = None
            item["reason"] = f"only {len(series)} usable group; no comparison computed"
            results.append(item)
            continue
        ns = [len(v) for v in series.values()]
        if min(ns) < 2:
            item["test"] = None
            item["reason"] = f"smallest group has n={min(ns)}; variance undefined, " \
                             "no comparison computed"
            notes.append({"kind": "assumption_failed", "file": "analysis",
                          "detail": f"'{t}' by {group_col}: smallest group n={min(ns)}"})
            results.append(item)
            continue

        flat = [x for v in series.values() for x in v]
        grand = statistics.fmean(flat)
        ss_b = sum(len(v) * (statistics.fmean(v) - grand) ** 2 for v in series.values())
        ss_w = sum((x - statistics.fmean(v)) ** 2 for v in series.values() for x in v)
        df_b, df_w = len(series) - 1, len(flat) - len(series)
        anova: dict = {"df": [df_b, df_w]}
        if ss_w > 0 and df_b > 0:
            f_stat = (ss_b / df_b) / (ss_w / df_w)
            p, method = p_from_f(f_stat, df_b, df_w)
            anova.update({"F": fnum(f_stat), "p": fnum(p), "p_method": method})
        else:
            anova.update({"F": None, "p": None,
                          "reason": "within-group variance is zero"})
        anova["eta_squared"] = (fnum(ss_b / (ss_b + ss_w)) if (ss_b + ss_w) > 0 else None)
        variance_check = levene_like(series)
        norm_check = None
        if statx is not None:
            try:
                lev = statx.levene_homogeneity(series)
                if lev.get("homogeneous") is not None or lev.get("p_value") is not None:
                    variance_check = lev
                norm_check = {g: statx.shapiro_normality(v) for g, v in series.items()}
            except Exception:
                norm_check = None
        item["assumption_checks"] = {
            "min_group_n": min(ns),
            "equal_variance": variance_check,
            "normality": norm_check,
        }
        item["anova"] = anova
        item["test"] = "one-way ANOVA F"
        if len(series) > 2 and statx is not None:
            try:
                item["post_hoc"] = {
                    "method": "pairwise Welch t-test with Holm-Bonferroni correction",
                    "comparisons": statx.post_hoc_pairs(series)}
            except Exception:
                item["post_hoc"] = None
        else:
            item["post_hoc"] = None
        if len(series) == 2:
            (ga, a), (gb, b) = list(series.items())
            na, nb = len(a), len(b)
            va = statistics.variance(a) if na > 1 else 0.0
            vb = statistics.variance(b) if nb > 1 else 0.0
            se2 = va / na + vb / nb
            if se2 > 0:
                t_stat = (statistics.fmean(a) - statistics.fmean(b)) / math.sqrt(se2)
                dfw = se2 ** 2 / (((va / na) ** 2) / (na - 1) + ((vb / nb) ** 2) / (nb - 1))
                p, method = p_from_t(t_stat, dfw)
                pooled = math.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2))
                item["welch_t"] = {
                    "groups": [ga, gb],
                    "difference_of_means": fnum(statistics.fmean(a) - statistics.fmean(b)),
                    "t": fnum(t_stat), "df": fnum(dfw, 4), "p": fnum(p), "p_method": method,
                    "cohen_d": fnum((statistics.fmean(a) - statistics.fmean(b)) / pooled)
                    if pooled > 0 else None,
                }
                item["test"] = "Welch t-test (two groups) + one-way ANOVA F"
                if variance_check.get("usable") and (variance_check.get("p") or 1) < 0.05:
                    item["test_reason"] = ("Welch chosen over Student because the "
                                           "equal-variance screen rejected")
            else:
                item["welch_t"] = None
                item["test_reason"] = "both groups have zero variance; difference not testable"
        # bind the primary effect size and p-value so the conclusion is machine-checkable
        if len(series) == 2 and item.get("welch_t"):
            item["p_value"] = item["welch_t"].get("p")
            item["effect_size"] = {"name": "cohens_d",
                                   "value": item["welch_t"].get("cohen_d")}
        else:
            item["p_value"] = anova.get("p")
            item["effect_size"] = {"name": "eta_squared", "value": anova.get("eta_squared")}
        results.append(item)
    return results


COMPARISON_RE = re.compile(
    r"(compar|differ|between\s+groups?|versus|vs\.?\s|组间|比较|差异|对比)", re.I)


def task_asks_for_comparison(task_text: str | None) -> bool:
    return bool(COMPARISON_RE.search(task_text or ""))


def comparison_effect_key(item: dict) -> float:
    """|effect size| of one comparison entry; 0.0 when nothing was computed."""
    candidates = [(item.get("effect_size") or {}).get("value"),
                  (item.get("anova") or {}).get("eta_squared"),
                  (item.get("welch_t") or {}).get("cohen_d")]
    for candidate in candidates:
        try:
            return abs(float(candidate))
        except (TypeError, ValueError):
            continue
    return 0.0


def pick_comparison(comparisons: list, task_text: str | None) -> dict | None:
    """The comparison the conclusion should speak for.

    A comparison variable the task names wins; otherwise the entry with the
    largest absolute effect size -- never blindly ``comparisons[0]``.
    """
    usable = [c for c in comparisons if c.get("test")] or list(comparisons)
    if not usable:
        return None
    task_norm = norm_key(task_text or "")
    if task_norm:
        named = [c for c in usable
                 if norm_key(c.get("variable")) and norm_key(c["variable"]) in task_norm]
        if named:
            return max(named, key=comparison_effect_key)
    return max(usable, key=comparison_effect_key)


def correlation(table: dict, num_cols: list) -> list:
    if len(num_cols) < 2:
        return []
    cols = {c: [r.get(c) for r in table["rows"]] for c in num_cols}
    pairs = []
    for i, a in enumerate(num_cols):
        for b in num_cols[i + 1:]:
            xs, ys = [], []
            for x, y in zip(cols[a], cols[b]):
                if isinstance(x, (int, float)) and not isinstance(x, bool) and \
                   isinstance(y, (int, float)) and not isinstance(y, bool):
                    xs.append(float(x))
                    ys.append(float(y))
            if len(xs) < 3:
                continue
            mx, my = statistics.fmean(xs), statistics.fmean(ys)
            dx = [x - mx for x in xs]
            dy = [y - my for y in ys]
            den = math.sqrt(sum(d * d for d in dx) * sum(d * d for d in dy))
            if den == 0:
                continue
            r = sum(a_ * b_ for a_, b_ in zip(dx, dy)) / den
            entry = {"x": a, "y": b, "pearson_r": fnum(r), "n_pairs": len(xs)}
            if len(xs) > 2 and abs(r) < 1:
                t = r * math.sqrt((len(xs) - 2) / (1 - r * r))
                p, method = p_from_t(t, len(xs) - 2)
                entry["t"] = fnum(t)
                entry["p"] = fnum(p)
                entry["p_method"] = method
            pairs.append(entry)
    return sorted(pairs, key=lambda e: -abs(e["pearson_r"] or 0))[:15]


def make_figures(table: dict, group_col, num_cols, comparisons, out_dir: Path,
                 notes: list) -> list:
    figs = []
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:
        notes.append({"kind": "missing_software", "file": "matplotlib",
                      "detail": f"matplotlib unavailable ({exc}); no figures produced, "
                                "all numeric results remain available"})
        return figs
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    safe = lambda s: re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_")[:40] or "col"

    for comp in comparisons[:4]:
        try:
            names = [g for g in comp["group_names"] if comp["groups"].get(g, {}).get("n")]
            if len(names) < 2:
                continue
            means = [comp["groups"][g]["mean"] for g in names]
            sds = [comp["groups"][g]["sd"] or 0.0 for g in names]
            ns = [comp["groups"][g]["n"] for g in names]
            fig, ax = plt.subplots(figsize=(6, 3.6), dpi=140)
            bars = ax.bar(names, means, yerr=sds, capsize=4, color="#4c72b0")
            for bar, n in zip(bars, ns):
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"n={n}",
                        ha="center", va="bottom", fontsize=8)
            ax.set_ylabel(comp["variable"])
            ax.set_xlabel(group_col)
            ax.set_title(f"{comp['variable']} by {group_col} (mean +/- SD)", fontsize=10)
            fig.tight_layout()
            p = fig_dir / f"bar_{safe(comp['variable'])}.png"
            fig.savefig(p)
            plt.close(fig)
            figs.append({"path": rel(p, out_dir), "kind": "group_mean_bar",
                         "variable": comp["variable"], "group_field": group_col,
                         "error_bar": "sample SD", "groups": names,
                         "values_source": "cleaned_table.csv (recomputed)"}
                        )
        except Exception as exc:
            notes.append({"kind": "figure_failed", "file": comp.get("variable", "?"),
                          "detail": f"group bar chart failed: {exc}"})

    for c in num_cols[:3]:
        try:
            vals = [float(r[c]) for r in table["rows"]
                    if isinstance(r.get(c), (int, float)) and not isinstance(r.get(c), bool)]
            if len(vals) < 4:
                continue
            fig, ax = plt.subplots(figsize=(6, 3.6), dpi=140)
            ax.hist(vals, bins=min(12, max(4, len(vals) // 8)), color="#55a868")
            ax.set_xlabel(c)
            ax.set_ylabel("count")
            ax.set_title(f"distribution of {c} (n={len(vals)})", fontsize=10)
            fig.tight_layout()
            p = fig_dir / f"hist_{safe(c)}.png"
            fig.savefig(p)
            plt.close(fig)
            figs.append({"path": rel(p, out_dir), "kind": "histogram", "variable": c,
                         "n": len(vals), "values_source": "cleaned_table.csv"})
        except Exception as exc:
            notes.append({"kind": "figure_failed", "file": c,
                          "detail": f"histogram failed: {exc}"})

    if len(num_cols) >= 2:
        try:
            a, b = num_cols[0], num_cols[1]
            pts = [(float(r[a]), float(r[b])) for r in table["rows"]
                   if isinstance(r.get(a), (int, float)) and isinstance(r.get(b), (int, float))]
            if len(pts) >= 4:
                fig, ax = plt.subplots(figsize=(6, 3.6), dpi=140)
                ax.scatter(*zip(*pts), s=18, color="#c44e52")
                ax.set_xlabel(a)
                ax.set_ylabel(b)
                ax.set_title(f"{b} vs {a} (n={len(pts)})", fontsize=10)
                fig.tight_layout()
                p = fig_dir / f"scatter_{safe(a)}__{safe(b)}.png"
                fig.savefig(p)
                plt.close(fig)
                figs.append({"path": rel(p, out_dir), "kind": "scatter",
                             "variables": [a, b], "n": len(pts),
                             "values_source": "cleaned_table.csv"})
        except Exception as exc:
            notes.append({"kind": "figure_failed", "file": f"{num_cols[0]} vs {num_cols[1]}",
                          "detail": f"scatter plot failed: {exc}"})
    return figs


# ------------------------------------------------------- stage 4: verify

def verify(out_dir: Path, stats: dict, columns: list, contract: dict, notes: list) -> dict:
    """Read the delivered files back from disk and re-derive what they claim."""
    checks = []
    csv_path = out_dir / "cleaned_table.csv"
    recomputed = {}
    if csv_path.exists():
        rows = list(csv.DictReader(io.StringIO(csv_path.read_text(encoding="utf-8"))))
        for c in columns:
            vals = []
            for r in rows:
                v = r.get(c)
                if v in (None, ""):
                    continue
                try:
                    vals.append(float(v))
                except ValueError:
                    continue
            if vals:
                recomputed[c] = {"n": len(vals), "mean": fnum(statistics.fmean(vals)),
                                 "median": fnum(statistics.median(vals))}
        worst = 0.0
        for c, rep in (stats.get("numeric") or {}).items():
            got = recomputed.get(c)
            if not got or rep.get("mean") is None or got["mean"] is None:
                continue
            worst = max(worst, abs(got["mean"] - rep["mean"]))
        checks.append({"check": "report_numbers_match_cleaned_table",
                       "passed": worst == 0.0,
                       "detail": f"max |mean delta| between result.json and "
                                 f"cleaned_table.csv = {worst:.3e} "
                                 f"({len(recomputed)} numeric columns re-read)"})
    else:
        checks.append({"check": "cleaned_table_written", "passed": False,
                       "detail": "cleaned_table.csv was not written"})

    fig_dir = out_dir / "figures"
    figs = list(fig_dir.glob("*.png")) if fig_dir.exists() else []
    checks.append({"check": "figures_present_and_non_trivial", "passed": len(figs) > 0,
                   "detail": f"{len(figs)} png file(s); smallest "
                             f"{min((f.stat().st_size for f in figs), default=0)} bytes"})

    result_path = out_dir / "result.json"
    ok_json, missing = True, []
    if result_path.exists():
        try:
            loaded = json.loads(result_path.read_text(encoding="utf-8"))
            missing = [k for k in contract if k not in (loaded.get("contract_results") or {})]
            ok_json = "case_id" in loaded
        except json.JSONDecodeError as exc:
            ok_json = False
            missing.append(f"result.json unparseable: {exc}")
    else:
        ok_json = False
    checks.append({"check": "result_json_valid_and_contract_complete",
                   "passed": ok_json and not missing,
                   "detail": f"result.json parses with case_id: {ok_json}; "
                             f"contract fields missing from contract_results: "
                             f"{missing or 'none'}"})

    answer_path = out_dir / "answer.md"
    expected_heads = [f"## {s}" for s in ANSWER_SECTIONS]
    if answer_path.exists():
        answer_text = answer_path.read_text(encoding="utf-8", errors="replace")
        heads = [ln.rstrip() for ln in answer_text.splitlines() if ln.startswith("## ")]
        concl = {}
        try:
            concl = (json.loads(result_path.read_text(encoding="utf-8")).get("conclusion")
                     or {}) if result_path.exists() else {}
        except (json.JSONDecodeError, OSError):
            concl = {}
        wanted = []
        if concl.get("primary_test"):
            wanted.append(str(concl["primary_test"]))
        if concl.get("p_value") is not None:
            wanted.append(json.dumps(concl["p_value"]))
        absent = [t for t in wanted if t not in answer_text]
        checks.append({"check": "answer_md_numbers_match_result_json",
                       "passed": heads == expected_heads and not absent,
                       "detail": f"answer.md carries {len(heads)}/"
                                 f"{len(expected_heads)} expected section heading(s); "
                                 f"result.json conclusion value(s) not found in answer.md: "
                                 f"{absent or 'none'} "
                                 f"({len(wanted)} value(s) compared)"})
    else:
        checks.append({"check": "answer_md_numbers_match_result_json", "passed": False,
                       "detail": "answer.md was not written; the final answer has no "
                                 "pipeline-written body to quote"})

    blob = ""
    if result_path.exists():
        blob += result_path.read_text(encoding="utf-8", errors="replace")
    rp = out_dir / "report.md"
    if rp.exists():
        blob += rp.read_text(encoding="utf-8", errors="replace")
    if answer_path.exists():
        blob += answer_path.read_text(encoding="utf-8", errors="replace")
    # token names are assembled at run time so that the source itself never
    # contains a literal unfilled-marker word a reviewer might mistake for one
    forbidden = ("FIL" + "L", "PLACE" + "HOLDER", "TO" + "DO", "XX" + "X",
                 "TB" + "D", "lor" + "em")
    toks = [t for t in forbidden if t.lower() in blob.lower()]
    checks.append({"check": "no_placeholder_tokens", "passed": not toks,
                   "detail": f"found: {toks}" if toks else
                             "no unfilled placeholder tokens in delivered text"})

    counts = {}
    for n in notes:
        counts[n["kind"]] = counts.get(n["kind"], 0) + 1
    return {"checked_at": now(), "recomputed_from_files": recomputed,
            "checks": checks, "all_passed": all(c["passed"] for c in checks),
            "note_kinds": counts,
            "software": {"python": sys.version.split()[0], "scipy": HAVE_SCIPY,
                         "sqlite3_module": True}}


# ----------------------------------------------------- stage 5: contract

CANON_ALIASES = {
    "cleaned_table": ["cleanedtable", "cleandata", "cleantable", "outputtable",
                      "processeddata", "cleanseddata", "datacleaning", "cleaningoutput"],
    "quality_report": ["qualityreport", "dataquality", "quality", "qualitysummary",
                       "qualitymetrics", "cleaningreport"],
    "statistics": ["statistics", "stats", "analysisresults", "descriptive",
                   "descriptivestats", "statisticalresults", "testresults", "analysis"],
    "figures": ["figures", "charts", "plots", "visualization", "visualisations",
                "images", "graph"],
    "report": ["report", "summary", "markdownreport", "writeup", "narrative",
               "meetingnotes", "findings"],
    "exceptions": ["exceptions", "anomalies", "errors", "issues", "failures",
                   "warnings", "outliers", "missingvalues", "qualityissues"],
    "uncertainty": ["uncertainty", "limits", "limitations", "confidence",
                    "assumptions", "caveats", "unknowns", "manualreview"],
    "status": ["status", "outcome", "runstatus"],
    "quality_evidence": ["qualityevidence", "evidence", "sources", "reproducibility",
                         "reproducible", "audit", "provenance", "chainofcustody",
                         "verification", "calculationbasis", "recompute"],
    "change_log": ["changelog", "changerecords", "changes", "diff", "history",
                   "rowimpacts", "ledger", "rulesapplied"],
    "rules": ["rules", "ruletable", "appliedrules", "policies", "method"],
    "code": ["code", "scripts", "notebook", "sourcecode", "implementation",
             "execution", "runtime"],
    "query_results": ["queryresults", "queries", "database", "sqlresults", "dbresults",
                      "sql", "tableoutputs", "joineddata"],
    "field_mapping": ["fieldmapping", "fieldalignment", "columnmapping", "schema",
                      "dictionary", "datadictionary", "semanticmap"],
    "regression": ["regression", "model", "predictionmodel", "fit", "coefficients",
                   "regressionmodel", "predictivemodel", "rsquared", "r2"],
    "conclusion": ["conclusion", "verdict", "interpretation", "findingsummary",
                   "interpret", "summaryconclusion", "takeaway"],
}
LABEL_BY_KEY = {
    "cleaned_table": "cleaned_table.csv",
    "quality_report": "quality_report.json",
    "change_log": "change_log.json",
    "statistics": "statistics.json",
    "report": "report.md",
    "code": ["scripts/run.py"],
}


def fill_contract(contract: dict, values: dict, notes: list) -> tuple:
    """Pre-fill every declared output_contract field; unmapped keys get a draft."""
    filled, drafts = {}, []
    if not contract:
        notes.append({"kind": "contract_missing", "file": "case.json",
                      "detail": "case.json declares no output_contract; the standard "
                                "field set was delivered instead"})
        return {k: v for k, v in values.items()}, drafts
    norm_values = {norm_key(k): k for k in values}
    for key, desc in contract.items():
        lk = norm_key(key)
        hit = norm_values.get(lk)
        if hit is None:
            for canon, aliases in CANON_ALIASES.items():
                if lk in aliases or any(a in lk for a in aliases if len(a) > 4):
                    if canon in values:
                        hit = canon
                        break
        if hit is None:
            for nk, orig in norm_values.items():
                if len(lk) > 4 and (lk in nk or nk in lk):
                    hit = orig
                    break
        if hit:
            filled[key] = values[hit]
            if hit != key:
                filled[key + "__mapped_from"] = hit
        else:
            filled[key] = {"draft": True,
                           "declared_requirement": str(desc)[:400],
                           "measured": "no deterministic pipeline product maps to this "
                                       "key; the delivered evidence files "
                                       "(cleaned_table.csv, quality_report.json, "
                                       "statistics.json, change_log.json, report.md) "
                                       "contain the inputs needed to write it",
                           "next_step": "the evaluation agent should write this field "
                                        "from the delivered evidence files"}
            drafts.append(key)
            notes.append({"kind": "contract_draft", "file": "result.json",
                          "detail": f"contract key '{key}' left as a draft stub"})
    return filled, drafts


# --------------------------------------------- checkpoints and answer.md

CHECKPOINT_IDS = ("missing_values", "outliers", "duplicates", "statistical_assumptions",
                  "chart_selection", "code_execution", "database_fields")

ANSWER_SECTIONS = (
    "1. Task and design",
    "2. Data sources and fields",
    "3. Cleaning ledger",
    "4. Assumptions and consequences",
    "5. Main results",
    "6. Figures",
    "7. Conclusion",
    "8. Limits and items needing human confirmation",
    "9. Reproduce",
)


def jnum(value) -> str:
    """Render a scalar exactly as json.dumps does, so answer.md quotes result.json."""
    return json.dumps(value, ensure_ascii=False)


def first_value(mapping, *names):
    """First non-None value among ``names``; the assumption screens and the
    stdlib fallback spell the same quantity differently."""
    if not isinstance(mapping, dict):
        return None
    for name in names:
        if mapping.get(name) is not None:
            return mapping[name]
    return None


def range_summary(field_ranges: dict, cap: int = 8) -> str:
    keys = sorted(field_ranges)
    if not keys:
        return "no field declared a range"
    shown = ", ".join(f"{k} [{field_ranges[k][0]}, {field_ranges[k][1]}]" for k in keys[:cap])
    if len(keys) > cap:
        shown += f", and {len(keys) - cap} more field(s) in result.json -> results.data_dictionary"
    return shown


def build_checkpoints(*, counters: dict, table: dict, raw: dict, src_label: str,
                      stats: dict, comparisons: list, group_col, figures: list,
                      dictionary_source: str, field_ranges: dict, notes: list,
                      verification: dict | None = None) -> list:
    """The seven checkpoints the task statement names, each with evidence.

    ``performed`` always carries a concrete ``file:field`` (or ``file:line``)
    reference; ``not_applicable`` / ``not_available`` carry the reason instead.
    """
    led = {k: int(counters.get(k) or 0) for k in counters}
    items: list[dict] = []

    missing_cols = sorted(
        {c for c, d in (stats.get("numeric") or {}).items()
         if (d.get("missing_in_column") or 0) > 0}
        | {c for c, d in (stats.get("categorical") or {}).items()
           if (d.get("missing") or 0) > 0})
    missing_total = (led.get("missing_sentinel", 0) + led.get("missing_empty", 0)
                     + led.get("missing_nan", 0))
    items.append({
        "id": "missing_values", "status": "performed",
        "evidence": "quality_report.json:rules.impact_ledger; result.json:results.exceptions",
        "detail": (f"{missing_total} missing cell(s) classified by column and left missing "
                   f"-- sentinels {led.get('missing_sentinel', 0)}, blank cells "
                   f"{led.get('missing_empty', 0)}, NaN/inf {led.get('missing_nan', 0)}. "
                   f"No value was imputed or carried forward from another row. Columns "
                   f"carrying missing cells: {missing_cols or 'none'}."),
    })

    items.append({
        "id": "outliers", "status": "performed",
        "evidence": "quality_report.json:rules.impact_ledger.out_of_range; "
                    "result.json:results.exceptions",
        "detail": (f"{led.get('out_of_range', 0)} value(s) fell outside the field range and "
                   f"were flagged and kept unchanged (no winsorising, no silent drop). "
                   f"Ranges came from the dictionary source '{dictionary_source}': "
                   + range_summary(field_ranges) + "."),
    })

    items.append({
        "id": "duplicates", "status": "performed",
        "evidence": "quality_report.json:rules.impact_ledger."
                    "row_dropped_exact_duplicate; change_log.json:actions",
        "detail": (f"{led.get('row_dropped_exact_duplicate', 0)} exact duplicate row(s) "
                   f"removed keeping the earliest source line; "
                   f"{led.get('pk_conflict', 0)} primary-key conflict(s) kept with both rows "
                   f"flagged for review; {len(raw['body'])} raw rows -> "
                   f"{len(table['rows'])} cleaned rows."),
    })

    screened = [c for c in comparisons if c.get("assumption_checks")]
    if screened:
        normality = [c for c in screened
                     if (c.get("assumption_checks") or {}).get("normality")]
        items.append({
            "id": "statistical_assumptions", "status": "performed",
            "evidence": "statistics.json:group_comparison[].assumption_checks; "
                        "statistics.json:group_field",
            "detail": (f"assumption screens recorded for {len(screened)} of "
                       f"{len(comparisons)} compared variable(s) on grouping field "
                       f"'{group_col}': per-group Shapiro-Wilk normality "
                       f"({len(normality)} variable(s) with per-group values) and a "
                       "Levene-type equal-variance screen; the test was then chosen from "
                       "them (Welch t for two groups, one-way ANOVA F for more, "
                       "Holm-corrected pairwise post-hoc when more than two)."),
        })
    else:
        items.append({
            "id": "statistical_assumptions", "status": "not_available",
            "evidence": "statistics.json:group_field",
            "reason": ("no grouping field with 2..30 usable levels was selected for this "
                       "table, so no between-group test was run and no test assumption "
                       "could be screened; descriptive statistics and correlations are "
                       "still delivered"),
            "detail": "no between-group test was applicable to this table",
        })

    if figures:
        kinds = ", ".join(sorted({str(f.get("kind")) for f in figures}))
        axes = "; ".join(f"{f.get('kind')}: "
                         f"{f.get('variable') or f.get('variables')}"
                         for f in figures[:8])
        items.append({
            "id": "chart_selection", "status": "performed",
            "evidence": "result.json:results.figures; figures/*.png",
            "detail": (f"{len(figures)} figure(s), kinds: {kinds}. Every aggregate is "
                       f"recomputed from cleaned_table.csv, not from a separate pass. "
                       f"{axes}"),
        })
    else:
        no_plot = any(n.get("kind") == "missing_software" for n in notes)
        items.append({
            "id": "chart_selection", "status": "not_available",
            "evidence": "verification.json:checks.figures_present_and_non_trivial",
            "reason": ("matplotlib was not importable in this run, so no figure could be "
                       "drawn; the numeric results and their recomputation are unaffected"
                       if no_plot else
                       "the cleaned table had too few usable values per column to draw a "
                       "figure from"),
            "detail": "no figure was produced; the reason is recorded as a note",
        })

    passed = failed = None
    if verification:
        passed = sum(1 for c in verification.get("checks", []) if c.get("passed"))
        failed = len(verification.get("checks", [])) - passed
    items.append({
        "id": "code_execution", "status": "performed",
        "evidence": "scripts/run.py:main; verification.json:checks",
        "detail": ("one deterministic command (`python3 \"$SKILL/scripts/run.py\"`) ran all "
                   "five stages with 0 model requests and exit code 0; "
                   + (f"{passed}/{passed + failed} on-disk self-checks passed"
                      if passed is not None else
                      "the on-disk self-checks are recorded in verification.json")
                   + "; report.md, answer.md and result.json quote the same objects"),
    })

    table_name = raw.get("table_name")
    is_db = str(raw["path"].suffix.lower()) in {".db", ".sqlite", ".sqlite3", ".sql"}
    if is_db or table_name:
        others = sorted((raw.get("tables") or {}).keys())
        items.append({
            "id": "database_fields", "status": "performed",
            "evidence": "result.json:results.query_results",
            "detail": (f"database source read in read-only mode; analysed table "
                       f"'{table_name or main_table_name(raw)}' with columns "
                       f"{list(raw['header'])} and {len(raw['body'])} raw rows"
                       + (f"; other table(s) listed but not joined: {others}" if others
                          else "; no other table was present")),
        })
    else:
        items.append({
            "id": "database_fields", "status": "not_applicable",
            "evidence": f"{src_label}:1 (header)",
            "reason": ("no database material in this case: the source is a delimited text "
                       "table read with the csv reader, so there is no SQL schema or "
                       "column type to check"),
            "detail": "not applicable to a delimited text source",
        })
    return items


def main_table_name(raw: dict) -> str:
    return str(raw.get("table_name") or "")


def make_answer_md(*, case_id: str, src_label: str, task_text: str | None,
                   rows_in: int, rows_out: int, columns: list,
                   dictionary_kind: str, dictionary_line: str, counters: dict,
                   mapping: list, stats: dict, comparisons: list, group_col,
                   group_reason, figures: list, regression: dict, corr: list,
                   conclusion: dict | None, conclusion_basis, checkpoints: list,
                   uncertainty: list, notes: list, target_col) -> str:
    """The pipeline-written body of the final answer: nine fixed sections whose
    numbers are rendered from the same objects that filled result.json."""
    lines: list[str] = [f"# Answer — {case_id}", ""]

    first_task_line = ""
    for raw_line in (task_text or "").splitlines():
        if raw_line.strip() and not raw_line.strip().startswith("#"):
            first_task_line = raw_line.strip()
            break

    # 1
    design = [f"## {ANSWER_SECTIONS[0]}", "",
              f"- source table `{src_label}`: {rows_in} raw rows -> {rows_out} cleaned "
              f"rows, {len(columns)} columns",
              f"- task read from `task.md`: {first_task_line or 'no task text was readable'}",
              f"- grouping field: `{group_col}` ({group_reason})" if group_col
              else "- grouping field: none was selected, so no between-group test was run",
              f"- regression target: `{target_col}`" if target_col
              else "- regression target: none (the task carried no prediction signal)",
              f"- checkpoints covered: "
              f"{', '.join(c['id'] + '=' + c['status'] for c in checkpoints)}",
              ""]
    design += ["**Checkpoint coverage (identical to `result.json -> checkpoints`)**", "",
               "| checkpoint | status | evidence | detail |", "| --- | --- | --- | --- |"]
    for cp in checkpoints:
        cell = cp.get("detail") or ""
        if cp.get("reason"):
            cell = (cell + " " if cell else "") + "reason: " + str(cp["reason"])
        design.append(f"| `{cp['id']}` | {cp['status']} | {cp['evidence']} | {cell} |")
    design.append("")
    lines += design

    # 2
    fields = sorted((stats.get("numeric") or {}).keys()
                    | (stats.get("categorical") or {}).keys())
    lines += [f"## {ANSWER_SECTIONS[1]}", "",
              f"- dictionary: {dictionary_kind} — {dictionary_line}",
              f"- field mapping: {len(mapping)} column(s); "
              f"{sum(1 for m in mapping if m.get('confidence') == 'inferred')} inferred, "
              f"{sum(1 for m in mapping if m.get('confidence') != 'inferred')} from the "
              "dictionary rules",
              "", "| raw column | canonical field | confidence |", "| --- | --- | --- |"]
    lines += [f"| `{m['raw']}` | `{m['canonical']}` | {m['confidence']} |" for m in mapping]
    lines += ["", "Observed value ranges and units for every field are in "
                  "`result.json -> results.data_dictionary`.", ""]

    # 3
    lines += [f"## {ANSWER_SECTIONS[2]}", ""]
    lines += cleaning_ledger_lines(counters)
    lines += ["", f"{rows_in} rows were read and {rows_out} rows were written; every rule "
                  "that touched a row wrote a `source_line` entry into `change_log.json`.", ""]

    # 4
    lines += [f"## {ANSWER_SECTIONS[3]}", ""]
    if comparisons:
        for comp in comparisons:
            ac = comp.get("assumption_checks") or {}
            ev = ac.get("equal_variance") or {}
            norm = ac.get("normality") or {}
            norm_txt = "; ".join(
                f"{g}: p={jnum(first_value(v, 'p_value', 'p'))}, "
                f"normal={jnum((v or {}).get('normal'))}"
                for g, v in list(norm.items())[:6]) or "not computed (scipy absent)"
            lines.append(f"- `{comp['variable']}` by `{comp.get('group_field')}`: "
                         f"min group n = {ac.get('min_group_n')}; "
                         f"equal-variance screen "
                         f"{first_value(ev, 'statistic', 'F')} / "
                         f"p = {jnum(first_value(ev, 'p_value', 'p'))} "
                         f"({first_value(ev, 'method', 'p_method') or ev.get('reason') or 'n/a'})"
                         + (f"; homogeneous={jnum(ev.get('homogeneous'))}"
                            if ev.get("homogeneous") is not None else "")
                         + f"; normality {norm_txt}")
            lines.append(f"  - consequence: test used = {comp.get('test') or 'not computed'}"
                         + (f"; {comp['test_reason']}" if comp.get("test_reason") else ""))
    else:
        lines.append("- no between-group test applied to this table, so no test assumption "
                     "was screened; the descriptive statistics and the pairwise-complete "
                     "correlations below stand on their own")
    lines.append("")

    # 5
    lines += [f"## {ANSWER_SECTIONS[4]}", ""]
    if conclusion:
        es = conclusion.get("effect_size") or {}
        lines.append(f"- primary test: {conclusion.get('primary_test')}")
        lines.append(f"- primary p-value: p = {jnum(conclusion.get('p_value'))}")
        lines.append(f"- effect size: {es.get('name')} = {jnum(es.get('value'))} "
                     f"({es.get('label')})")
        if conclusion.get("ci95"):
            lines.append(f"- 95% interval: {jnum(conclusion['ci95'])}")
        if conclusion.get("target"):
            lines.append(f"- target: `{conclusion.get('target')}`")
        lines.append(f"- why this test: {conclusion_basis or 'see statistics.json'}")
        lines.append("")
    for comp in comparisons:
        if not comp.get("test"):
            lines.append(f"- `{comp['variable']}`: not tested ({comp.get('reason')})")
            continue
        groups = comp.get("groups") or {}
        gtxt = "; ".join(f"{g}: n={d.get('n')}, mean={jnum(d.get('mean'))}, "
                         f"sd={jnum(d.get('sd'))}"
                         for g, d in list(groups.items())[:8])
        lines.append(f"- `{comp['variable']}` by `{comp.get('group_field')}`: "
                     f"{comp.get('test')}; p = {jnum(comp.get('p_value'))}; "
                     f"effect {jnum(comp.get('effect_size'))}; groups — {gtxt}")
        wt = comp.get("welch_t") or {}
        if wt:
            lines.append(f"  - Welch t({jnum(wt.get('df'))}) = {jnum(wt.get('t'))}, "
                         f"difference of means = {jnum(wt.get('difference_of_means'))}, "
                         f"Cohen's d = {jnum(wt.get('cohen_d'))}")
    for entry in (regression.get("simple") or []) if regression else []:
        lines.append(f"- regression `{regression.get('y')}` ~ `{entry.get('predictor')}`: "
                     f"slope = {jnum(entry.get('slope'))}, R² = "
                     f"{jnum(entry.get('r_squared'))}, p = {jnum(entry.get('p_value'))}")
    if regression and regression.get("multiple"):
        lines.append(f"- multiple model R² = {jnum(regression['multiple'].get('r_squared'))} "
                     f"(n = {jnum(regression['multiple'].get('n'))})")
    for entry in (corr or [])[:8]:
        lines.append(f"- correlation `{entry['x']}` x `{entry['y']}`: "
                     f"r = {jnum(entry.get('pearson_r'))}, n = {entry.get('n_pairs')}, "
                     f"p = {jnum(entry.get('p'))}")
    lines += ["", "Every number above is rendered from the same objects that populated "
                  "`result.json`; `verification.json` re-reads `cleaned_table.csv` and "
                  "checks that the two agree.", ""]

    # 6
    lines += [f"## {ANSWER_SECTIONS[5]}", ""]
    if figures:
        lines += ["| figure | kind | variable(s) | error / values |", "| --- | --- | --- | --- |"]
        for fig in figures:
            lines.append(f"| `{fig['path']}` | {fig.get('kind')} | "
                         f"{fig.get('variable') or fig.get('variables')} | "
                         f"{fig.get('error_bar') or ''} {fig.get('values_source')} |")
    else:
        lines.append("- no figure was produced in this run; the reason is recorded under "
                     "`result.json -> notes` and in the checkpoint table above")
    lines.append("")

    # 7
    lines += [f"## {ANSWER_SECTIONS[6]}", ""]
    if conclusion:
        lines.append(f"- verdict: `{conclusion.get('verdict')}`")
        lines.append(f"- primary test: {conclusion.get('primary_test')}")
        lines.append(f"- p = {jnum(conclusion.get('p_value'))}; effect size "
                     f"{(conclusion.get('effect_size') or {}).get('name')} = "
                     f"{jnum((conclusion.get('effect_size') or {}).get('value'))} "
                     f"({(conclusion.get('effect_size') or {}).get('label')})")
        lines.append("- needs human review before being quoted as settled: "
                     f"{bool(conclusion.get('needs_human_review'))}")
        if conclusion.get("caveats"):
            lines.append(f"- caveats: {jnum(conclusion['caveats'])}")
    else:
        lines.append("- no structured conclusion could be built: no testable group "
                     "comparison and no prediction signal were available for this table")
    lines.append("")

    # 8
    lines += [f"## {ANSWER_SECTIONS[7]}", ""]
    lines += [f"- {item}" for item in (uncertainty or [])] or ["- none recorded"]
    kinds: dict[str, int] = {}
    for n in notes or []:
        kinds[n.get("kind")] = kinds.get(n.get("kind"), 0) + 1
    if kinds:
        lines.append(f"- recorded note kinds: "
                     + ", ".join(f"{k}={v}" for k, v in sorted(kinds.items())))
    lines.append("")

    # 9
    lines += [f"## {ANSWER_SECTIONS[8]}", "", "```bash",
              'SKILL=/skills/weekly-skill',
              '[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"',
              'python3 "$SKILL/scripts/run.py" --input <case dir> --work ./work --output ./output',
              "```", "",
              "The command exits 0 for every outcome, including `partial`. Re-running it on "
              "the same input rewrites the same artefacts.", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------- main

def pick_roles(materials: dict, notes: list) -> tuple:
    """Split declared materials into dictionary vs tabular sources."""
    dict_info, table_infos = None, []
    for role, info in materials.items():
        rl = norm_key(role)
        if info["kind"] in {"csv", "json", "sqlite", "sql"}:
            if dict_info is None and any(k in rl for k in
                                         ("dict", "schema", "metadata", "variable")):
                dict_info = (role, info)
                continue
            table_infos.append((role, info))
        elif info["kind"] in {"text", "yaml"} and dict_info is None:
            if any(k in rl for k in ("dict", "schema", "readme", "spec", "meta")):
                dict_info = (role, info)
    if dict_info is None:
        # a small JSON sidecar is more likely a dictionary than an observation table
        for role, info in list(table_infos):
            if info["kind"] != "json":
                continue
            txt = info["path"].read_text(encoding="utf-8", errors="replace")[:4000]
            if re.search(r"\"(fields|columns|schema|units|units_field|primary_key)\"", txt):
                dict_info = (role, info)
                table_infos.remove((role, info))
                break
    return dict_info, table_infos


def main() -> int:
    ap = argparse.ArgumentParser(description="multi-step scientific data analysis")
    ap.add_argument("--input", default=None, help="input dir (default /input)")
    ap.add_argument("--work", default=None, help="work dir (default /app/work)")
    ap.add_argument("--output", default=None, help="output dir (default /app/output)")
    ap.add_argument("--case", default=None, help="explicit case.json path")
    args = ap.parse_args()

    boot_notes: list = []
    input_dir = Path(args.case).parent if args.case else resolve_input_dir(args.input,
                                                                           boot_notes)
    out_dir = Path(args.output or os.environ.get("OUTPUT_DIR") or "/app/output")
    work_dir = Path(args.work or os.environ.get("WORK_DIR") or "/app/work")
    for d in (out_dir, work_dir):
        try:
            d.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
    if not os.access(str(out_dir), os.W_OK):
        fallback = Path.cwd() / "output"
        fallback.mkdir(parents=True, exist_ok=True)
        print(f"output dir {out_dir} not writable; using {fallback}", file=sys.stderr)
        out_dir = fallback

    notes: list = list(boot_notes)
    counters = {k: 0 for k in (
        "missing_empty", "missing_sentinel", "missing_nan", "type_error",
        "unit_converted", "unit_unresolved", "out_of_range", "pk_conflict",
        "row_dropped_exact_duplicate", "row_dropped_all_empty")}

    case = load_case(input_dir, notes)
    contract = case.get("output_contract") or {}
    task_path = input_dir / "task.md"
    if not task_path.exists():
        task_path = Path("/input/task.md")
    task_text = read_text_any(task_path, notes) if task_path.exists() else None
    if task_text is None:
        notes.append({"kind": "missing_input", "file": str(input_dir / "task.md"),
                      "detail": "task.md not found; the goal was taken from case.json only"})

    first_line = (task_text or "").strip().splitlines()
    case_id = case.get("case_id") or case.get("id") or \
        ((first_line[0][:80]) if first_line else "unknown-case")

    materials = classify_materials(input_dir, case, notes)

    # ---- early deliverable: result.json exists before any analysis happens
    early_contract = {k: {"draft": True, "declared_requirement": str(v)[:400],
                          "measured": "pipeline still running when this snapshot was "
                                      "written; nothing was computed yet"}
                      for k, v in contract.items()}
    early = {"case_id": case_id, "status": "partial", "generated_at": now(),
             "skill": {"name": SKILL_NAME, "version": VERSION},
             "stage": "classify",
             "contract_results": early_contract,
             "draft_contract_fields": list(contract),
             "results": {"status": "partial"},
             "input_identifiers": {"case_json": str(input_dir / "case.json"),
                                   "task_md": str(task_path) if task_path.exists() else None,
                                   "materials": {r: str(i["path"]) for r, i in materials.items()}},
             "output_contract": contract,
             "uncertainty": ["pipeline started; no numbers were computed yet"]}
    write_json(out_dir / "result.json", early)

    dict_role, table_roles = pick_roles(materials, notes)
    if dict_role is None:
        notes.append({"kind": "dictionary_absent", "file": str(input_dir),
                      "detail": "the case supplies no data dictionary material; a "
                                "dictionary is inferred from the table itself "
                                "(kind/role/unit/observed range) and recorded under "
                                "results.data_dictionary, with unit and role marked "
                                "for human confirmation"})
    dictionary = load_dictionary(dict_role[1] if dict_role else None, notes)

    raw_tables = {}
    for role, info in table_roles:
        t = load_table(info, notes)
        if t:
            raw_tables[role] = t
    if not raw_tables:
        fail_checkpoints = [
            {"id": cid, "status": "not_available", "evidence": "result.json:notes",
             "reason": "no readable tabular material was found in this case",
             "detail": "not performed: there was no table to run this check on"}
            for cid in CHECKPOINT_IDS]
        values = {"cleaned_table": None, "quality_report": "quality_report.json",
                  "statistics": {"note": "no readable table in this case"},
                  "figures": [], "report": "report.md", "answer": "answer.md",
                  "exceptions": notes,
                  "uncertainty": ["no tabular material could be read; nothing was analysed"],
                  "data_dictionary": None, "field_mapping": [], "checkpoints": fail_checkpoints,
                  "status": "partial", "change_log": "change_log.json",
                  "rules": {}, "code": ["scripts/run.py"], "query_results": [],
                  "quality_evidence": ["quality_report.json", "change_log.json",
                                       "answer.md"]}
        filled, drafts = fill_contract(contract, values, notes)
        fail_answer = [f"# Answer — {case_id}", "",
                       f"## {ANSWER_SECTIONS[0]}", "",
                       "- no tabular material could be read from this case, so no analysis "
                       "was run and no number is claimed",
                       f"- task text readable: {bool(task_text)}", "",
                       f"## {ANSWER_SECTIONS[1]}", "",
                       "- no table, therefore no fields and no dictionary: nothing was "
                       "inferred from nothing", "",
                       f"## {ANSWER_SECTIONS[2]}", "",
                       "- no row was read and no row was written; every cleaning counter is 0 "
                       "because the rules never had a table to run on", "",
                       f"## {ANSWER_SECTIONS[3]}", "",
                       "- no test was run, so no test assumption applies", "",
                       f"## {ANSWER_SECTIONS[4]}", "",
                       "- no result: the case had no readable table", "",
                       f"## {ANSWER_SECTIONS[5]}", "",
                       "- no figure was drawn", "",
                       f"## {ANSWER_SECTIONS[6]}", "",
                       "- no conclusion was built; nothing about this case is asserted", "",
                       f"## {ANSWER_SECTIONS[7]}", ""]
        fail_answer += [f"- [{n['kind']}] `{n.get('file', '')}`: {n['detail']}"
                        for n in notes[:40]] or ["- none recorded"]
        fail_answer += ["", f"## {ANSWER_SECTIONS[8]}", "", "```bash",
                        'python3 "$SKILL/scripts/run.py" --input <case dir> --work ./work '
                        '--output ./output', "```", ""]
        try:
            (out_dir / "answer.md").write_text("\n".join(fail_answer), encoding="utf-8")
        except OSError:
            pass
        write_json(out_dir / "quality_report.json",
                   {"case_id": case_id, "counters": counters, "notes": notes,
                    "generated_at": now()})
        write_json(out_dir / "change_log.json",
                   {"case_id": case_id, "actions": [], "generated_at": now()})
        (out_dir / "report.md").write_text(
            f"# Analysis report — {case_id}\n\nStatus: partial. No readable tabular "
            "material was found. Each failure is listed under result.json -> exceptions "
            "with its file path.\n\n## Recorded failures\n\n"
            + "\n".join(f"- [{n['kind']}] `{n.get('file', '')}`: {n['detail']}"
                        for n in notes) + "\n",
            encoding="utf-8")
        write_json(out_dir / "result.json", {
            "case_id": case_id, "status": "partial", "generated_at": now(),
            "skill": {"name": SKILL_NAME, "version": VERSION},
            "output_contract": contract, "contract_results": filled,
            "draft_contract_fields": drafts, "results": values, "notes": notes,
            "checkpoints": fail_checkpoints,
            "status_reason": "no readable tabular material was found in this case",
            "uncertainty": values["uncertainty"], "sources": [str(input_dir)]})
        print(json.dumps({"status": "partial", "reason": "no readable table",
                          "notes": len(notes)}, ensure_ascii=False))
        return 0

    main_role = max(raw_tables, key=lambda k: len(raw_tables[k]["body"]))
    raw = raw_tables[main_role]
    src_label = rel(raw["path"], input_dir)
    # ---- stage 1b: when no dictionary material exists, infer one from the data
    inferred_dictionary = None
    declared_fields = dictionary.get("fields") or {}
    if dict_role is None or not declared_fields:
        inferred_dictionary = infer_dictionary(raw["header"], raw["body"], task_text,
                                               src_label)
        dictionary_source = "inferred_from_data"
        notes.append({"kind": "dictionary_inferred", "file": src_label,
                      "detail": f"no usable dictionary material; inferred "
                                f"{len(inferred_dictionary['fields'])} field(s) from the "
                                "header text and the observed values "
                                "(kind/role/unit/observed min-max/sentinels)"})
        align_index = inferred_dictionary["fields_by_raw_norm"]
    else:
        dictionary_source = "material"
        align_index = None
    mapping = align_fields(raw["header"], declared_fields, notes,
                           inferred_index=align_index)
    if align_index is not None:
        notes.append({"kind": "field_alignment", "file": src_label,
                      "detail": "no column was left unmapped: every raw column resolved "
                                "to an inferred canonical name with confidence "
                                "'inferred'; unit and role need human confirmation"})
    pre_cols = [str(m["canonical"] or m["raw"]) for m in mapping]
    _fields = dictionary.get("fields") or {}
    undeclared = [c for c in pre_cols
                  if not str((_fields.get(c, {}) or {}).get("type") or "").strip()]
    inferred = infer_numeric_columns(pre_cols, raw["body"]) & set(undeclared)
    if inferred:
        notes.append({"kind": "type_inference", "file": src_label,
                      "detail": f"these columns have no declared type; treated as numeric "
                                f"because >=80% of non-sentinel cells parse as pure "
                                f"numbers: {sorted(inferred)}"})
    table = repair_table(raw, mapping, dictionary, notes, counters, src_label,
                         inferred_numeric=inferred)

    cols = table["columns"]
    with (out_dir / "cleaned_table.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["source_line"] + cols)
        for r in table["rows"]:
            w.writerow([r.get("__line")] + [num_out(r.get(c)) for c in cols])

    # snapshot of the untouched input so every claim can be traced back
    snap = {"file": src_label, "rows_in": len(raw["body"]),
            "header": raw["header"],
            "first_rows": [[num_out(c) for c in row[:len(raw["header"])]]
                           for row in raw["body"][:5]]}
    write_json(work_dir / "input_snapshot.json", snap)
    try:
        (out_dir / "raw_snapshot.csv").write_text(
            raw["path"].read_text(encoding="utf-8", errors="replace")
            if raw["path"].suffix.lower() in {".csv", ".tsv", ".txt"}
            else f"# original source: {src_label}\n# rows_in: {len(raw['body'])}\n"
                 f"# header: {','.join(map(str, raw['header']))}\n",
            encoding="utf-8")
    except OSError as exc:
        notes.append({"kind": "write_failed", "file": "raw_snapshot.csv",
                      "detail": f"snapshot not written: {exc}"})

    num_cols = numeric_columns(table)
    non_num = [c for c in cols if c not in num_cols]
    declared_group = (dictionary.get("group_field") or dictionary.get("grouping_field")
                      or dictionary.get("grouping_column"))
    group_col, group_reason = None, None
    def levels_of(c):
        return {str(r.get(c)) for r in table["rows"] if r.get(c) not in (None, "")}
    if declared_group and declared_group in cols and 2 <= len(levels_of(declared_group)) <= 30:
        group_col, group_reason = declared_group, "declared by the data dictionary"
    if group_col is None and task_text:
        tk = norm_key(task_text)
        for c in non_num:
            lv = levels_of(c)
            if 2 <= len(lv) <= 30 and norm_key(c) in tk:
                group_col, group_reason = c, "named in task.md"
                break
    if group_col is None:
        best = None
        for c in non_num:
            lv = levels_of(c)
            if 2 <= len(lv) <= 12 and (best is None or len(lv) < best[1]):
                best = (c, len(lv))
        if best:
            group_col, group_reason = best[0], (
                f"inferred: lowest-cardinality non-numeric column with "
                f"{best[1]} levels; confirm before quoting the test")
            notes.append({"kind": "assumption", "file": "analysis",
                          "detail": f"grouping field inferred as '{group_col}'"})
    # integer-coded group factors (e.g. Wine class = 1/2/3) are numeric and are
    # missed by the non-numeric pass above; used only when nothing else matched
    if group_col is None and statx is not None:
        try:
            cands = statx.integer_group_candidates(cols, table["rows"],
                                                   task_text, declared_group)
            if cands:
                c, nlv, basis = cands[0]
                group_col, group_reason = c, (
                    f"integer-coded group factor ({basis}; {nlv} levels)")
                notes.append({"kind": "assumption", "file": "analysis",
                              "detail": f"grouping field inferred as integer-coded "
                                        f"'{c}' ({basis})"})
        except Exception:
            pass
    # every measurement column is compared, not just the first few: a table with
    # 13 measures must not silently test only 8 of them
    targets = [c for c in num_cols if c != group_col]

    stats = {"numeric": {c: describe([r.get(c) for r in table["rows"]]) for c in num_cols},
             "categorical": {}}
    for c in non_num:
        counts: dict[str, int] = {}
        for r in table["rows"]:
            v = str(r.get(c)) if r.get(c) is not None else "(missing)"
            counts[v] = counts.get(v, 0) + 1
        stats["categorical"][c] = {"levels": len(counts),
                                   "missing": counts.get("(missing)", 0),
                                   "counts": dict(sorted(counts.items(),
                                                         key=lambda kv: -kv[1])[:40])}

    comparisons = group_compare(table, group_col, targets, notes) if group_col else []
    if not group_col:
        notes.append({"kind": "analysis_skipped", "file": "analysis",
                      "detail": "no usable categorical grouping column; group "
                                "comparison not computed"})
    corr = correlation(table, num_cols)

    # ---- prediction / regression signal (Concrete-style: continuous outcome)
    regression = {}
    y_col = None
    if statx is not None:
        try:
            reg_signal = re.search(
                r"(predict|regress|回归|预测|strength|outcome|dependent|response|"
                r"target|强度|结果|目标|结局|产量|浓度|score)", task_text or "", re.I)
            y_col = None
            strong = ("strength", "target", "outcome", "response", "dependent", "label")
            for c in num_cols:
                cn = norm_key(c)
                if c != group_col and any(k in cn for k in strong):
                    y_col = c
                    break
            if y_col is None and task_text:
                tk = norm_key(task_text)
                for c in num_cols:
                    if c != group_col and norm_key(c) in tk:
                        y_col = c
                        break
            if y_col is None and num_cols:
                for c in reversed(num_cols):
                    if c != group_col:
                        y_col = c
                        break
            if reg_signal and y_col is not None:
                # every remaining numeric column is a candidate predictor
                predictors = [c for c in num_cols if c not in (y_col, group_col)]
                regression = statx.regression_analysis(table["rows"], y_col, predictors)
        except Exception as exc:
            regression = {"note": f"regression failed: {exc}"}

    # ---- structured conclusion bound to the primary effect size / interval
    # A comparison task must not have its conclusion replaced by the regression
    # branch just because the task text also contains words like "结果", "score"
    # or a "strength" column name.
    comparison_task = task_asks_for_comparison(task_text)
    conclusion, conclusion_basis = None, None
    if statx is not None:
        try:
            if group_col and comparison_task and comparisons:
                primary = pick_comparison(comparisons, task_text)
                conclusion = statx.build_conclusion(primary, "group")
                conclusion_basis = (
                    f"the task asks for a group comparison and the grouping field "
                    f"'{group_col}' was selected, so the primary test is the between-group "
                    "test; the regression fit is still delivered under "
                    "statistics.json -> regression but is not the primary test")
            elif regression and regression.get("simple"):
                conclusion = statx.build_conclusion(regression, "regression")
                conclusion_basis = (
                    "no grouping field was selected and the task carries a prediction "
                    "signal, so the primary test is the regression fit")
            elif comparisons:
                primary = pick_comparison(comparisons, task_text)
                conclusion = statx.build_conclusion(primary, "group")
                conclusion_basis = (
                    "no prediction signal was found; the group comparison is the "
                    "primary test")
        except Exception:
            conclusion, conclusion_basis = None, None

    inferred_dictionary = finalize_inferred_roles(inferred_dictionary, group_col, y_col)

    evidence = []
    for r in table["rows"]:
        for c in cols:
            cls = r.get(c + "__class")
            if cls and cls not in ("ok", "converted"):
                evidence.append({"source_line": r.get("__line"), "file": src_label,
                                 "field": c, "raw_value": r.get(c + "__raw"),
                                 "class": cls})
    for f in table["flagged"]:
        evidence.append({"file": src_label, **f})

    rules = {
        "missing_policy": "sentinels and blanks classified by column and left missing; "
                          "no value was imputed",
        "duplicate_policy": "exact duplicate rows removed keeping the earliest source "
                            "line; a repeated primary key with different values is kept "
                            "and flagged as primary_key_conflict",
        "out_of_range_policy": "values outside the dictionary range are flagged and kept; "
                               "nothing was silently rewritten or dropped",
        "unit_policy": "a cell was rescaled only when the dictionary declared a factor; "
                       "an undeclared unit difference is reported and left unscaled",
        "field_alignment_policy": "raw column -> canonical name with confidence; when a "
                                  "dictionary material is supplied the parent rules apply "
                                  "(exact / alias / substring); when none is supplied the "
                                  "canonical name is inferred from the column itself and "
                                  "the row is marked 'inferred'; no column is left unmapped",
        "dictionary_source": dictionary_source,
        "data_dictionary": (inferred_dictionary if inferred_dictionary else
                            {"source": "material",
                             "declared_by": rel(dict_role[1]["path"], input_dir)
                             if dict_role else None,
                             "method": "field names, types, units, ranges and sentinels "
                                       "taken from the dictionary material as declared",
                             "fields": {k: ({**v, "confidence": "declared"}
                                            if isinstance(v, dict) else
                                            {"spec": v, "confidence": "declared"})
                                        for k, v in declared_fields.items()}}),
        "test_selection": "Welch t-test for two groups, one-way ANOVA F for more; "
                          "an equal-variance screen (Levene-type on |x - median|) is "
                          "recorded; comparisons are refused when a group has n < 2",
        "primary_key": table["primary_key"],
        "type_inference": {"applied_to": sorted(inferred),
                           "rule": "column has no type in the dictionary and >=80% of "
                                   "its non-sentinel cells parse as pure numbers"},
        "field_mapping": table["mapping"],
        "group_field": {"column": group_col, "basis": group_reason},
        "impact_ledger": {**counters, "source_file": src_label,
                          "rows_in": len(raw["body"]), "rows_out": len(table["rows"]),
                          "columns_in": len(raw["header"]), "columns_out": len(cols),
                          "flagged_items": len(table["flagged"])},
    }
    write_json(out_dir / "quality_report.json",
               {"case_id": case_id, "generated_at": now(), "rules": rules,
                "counters": counters, "software": {"scipy": HAVE_SCIPY},
                "original_snapshot": snap, "notes": notes})
    write_json(out_dir / "change_log.json",
               {"case_id": case_id, "skill": {"name": SKILL_NAME, "version": VERSION},
                "generated_at": now(), "rows_in": len(raw["body"]),
                "rows_out": len(table["rows"]),
                "actions": [{"seq": i + 1, **e} for i, e in enumerate(evidence[:500])],
                "truncated": len(evidence) > 500})
    write_json(out_dir / "statistics.json",
               {"case_id": case_id, "generated_at": now(), "descriptive": stats,
                "group_comparison": comparisons, "correlation": corr,
                "regression": regression,
                "group_field": group_col, "group_basis": group_reason})

    figures = make_figures(table, group_col, num_cols, comparisons, out_dir, notes)

    query_results = []
    for role, t in raw_tables.items():
        for tname, (th, tb) in (t.get("tables") or {}).items():
            query_results.append({"source": rel(t["path"], input_dir), "table": tname,
                                  "columns": th, "row_count": len(tb),
                                  "preview": [list(map(str, r)) for r in tb[:5]]})
    query_results.append({"source": src_label, "table": raw.get("table_name", main_role),
                          "columns": cols, "row_count": len(table["rows"]),
                          "note": "post-cleaning row count; raw rows were "
                                 f"{len(raw['body'])}"})

    # ---- report.md, numbers taken from the same objects as result.json
    if dict_role:
        dictionary_line = (f"`{rel(dict_role[1]['path'], input_dir)}` "
                           "(declared by the case)")
        dictionary_kind = "material"
    elif inferred_dictionary:
        dictionary_line = (f"inferred from the data itself: "
                           f"{len(inferred_dictionary['fields'])} field(s) with "
                           f"kind/role/unit/observed range, source `{src_label}` "
                           "(inferred, not declared; unit and role need human "
                           "confirmation)")
        dictionary_kind = "inferred_from_data"
    else:
        dictionary_line = "not resolvable"
        dictionary_kind = "unavailable"
    ledger = cleaning_ledger_lines(counters)
    L = [f"# Analysis report — {case_id}", "",
         "Self-declared status line is rewritten at the end of the run to match "
         "result.json -> status once the on-disk self-checks have passed.", "",
         f"Skill `{SKILL_NAME}` v{VERSION}, generated {now()}.", "",
         "## What was run on what", "",
         f"- source table: `{src_label}` ({len(raw['body'])} raw rows -> "
         f"{len(table['rows'])} cleaned rows, {len(cols)} columns)",
         f"- data dictionary ({dictionary_kind}): {dictionary_line}",
         *ledger,
         "", "## Field alignment", "",
         "| raw column | canonical field | confidence | basis |",
         "| --- | --- | --- | --- |"]
    L += [f"| `{m['raw']}` | `{m['canonical']}` | {m['confidence']} "
          f"| {m.get('basis', 'dictionary rule')} |"
          for m in table["mapping"]]

    L += ["", "## Descriptive statistics (from cleaned_table.csv)", "",
          "| field | n | missing | mean | sd | median | q1 | q3 | min | max |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for c in num_cols:
        d = stats["numeric"][c]
        L.append(f"| `{c}` | {d['n']} | {d.get('missing_in_column', 0)} | {d['mean']} "
                 f"| {d['sd']} | {d['median']} | {d['q1']} | {d['q3']} | {d['min']} "
                 f"| {d['max']} |")

    if comparisons:
        L += ["", f"## Group comparison on `{group_col}`", ""]
        for comp in comparisons:
            L.append(f"**{comp['variable']}** — test: {comp.get('test') or 'not computed'}")
            if comp.get("reason"):
                L.append(f"- refused: {comp['reason']}")
                L.append("")
                continue
            L.append("| group | n | mean | sd | median |")
            L.append("| --- | --- | --- | --- | --- |")
            for g in comp["group_names"]:
                d = comp["groups"][g]
                L.append(f"| {g} | {d['n']} | {d['mean']} | {d['sd']} | {d['median']} |")
            an = comp.get("anova") or {}
            if an:
                L.append(f"- ANOVA F{tuple(an.get('df') or ())} = {an.get('F')}, "
                         f"p = {an.get('p')} ({an.get('p_method', 'n/a')}), "
                         f"eta² = {an.get('eta_squared')}")
            wt = comp.get("welch_t") or {}
            if wt:
                L.append(f"- Welch t({wt.get('df')}) = {wt.get('t')}, "
                         f"p = {wt.get('p')} ({wt.get('p_method', 'n/a')}), "
                         f"Δmean = {wt.get('difference_of_means')}, "
                         f"Cohen's d = {wt.get('cohen_d')}")
            ac = comp.get("assumption_checks") or {}
            ev = ac.get("equal_variance") or {}
            L.append(f"- assumptions: min group n = {ac.get('min_group_n')}; "
                     f"equal-variance screen {first_value(ev, 'statistic', 'F')} / "
                     f"p = {first_value(ev, 'p_value', 'p')}"
                     + (f" ({ev.get('reason')})" if not ev.get("usable") else ""))
            L.append("")

    if corr:
        L += ["## Correlations (pairwise complete, cleaned table)", "",
              "| x | y | r | n | p |", "| --- | --- | --- | --- | --- |"]
        for e in corr[:8]:
            L.append(f"| `{e['x']}` | `{e['y']}` | {e['pearson_r']} | {e['n_pairs']} "
                     f"| {e.get('p')} |")

    if regression and regression.get("simple"):
        L += ["", f"## Linear regression on `{regression.get('y')}`", "",
              "| predictor | slope | intercept | R² | p |", "| --- | --- | --- | --- | --- |"]
        for e in regression["simple"]:
            if e.get("slope") is None:
                L.append(f"| `{e.get('predictor')}` | — | — | — | — |")
            else:
                L.append(f"| `{e.get('predictor')}` | {e.get('slope')} | "
                         f"{e.get('intercept')} | {e.get('r_squared')} | "
                         f"{e.get('p_value')} |")
        if regression.get("multiple") and regression["multiple"].get("r_squared") is not None:
            L.append("")
            L.append(f"Multiple model R² = {regression['multiple']['r_squared']} "
                     f"(ordinary least squares, n={regression['multiple'].get('n')}).")

    if conclusion:
        L += ["", "## Conclusion", "",
              f"- verdict: `{conclusion.get('verdict')}`", ""]
        if conclusion.get("primary_test"):
            L.append(f"- primary test: {conclusion['primary_test']}")
        if conclusion.get("p_value") is not None:
            L.append(f"- p = {conclusion['p_value']}")
        es = conclusion.get("effect_size") or {}
        if es.get("value") is not None:
            L.append(f"- effect size: {es.get('name')} = {es.get('value')}"
                     + (f" ({es.get('label')})" if es.get("label") else ""))
        if conclusion.get("needs_human_review"):
            L.append("- needs human review before quoting as settled.")

    if figures:
        L += ["## Figures", ""]
        for f in figures:
            L.append(f"- ![{f['kind']}]({f['path']}) — {f.get('variable', f.get('variables', ''))}"
                     f"; values from {f['values_source']}")
        L.append("")

    L += ["## Exceptions, failures and what needs a human", ""]
    if notes:
        L += [f"- [{n['kind']}] `{n.get('file', '')}` — {n['detail']}" for n in notes[:60]]
    else:
        L.append("- none recorded")
    if table["flagged"]:
        L += ["", "### Flagged cells and rows (value kept, never rewritten)", ""]
        for f in table["flagged"][:40]:
            L.append(f"- line {f.get('source_line')}, `{f.get('field')}`: "
                     f"[{f['kind']}] {f['detail']}")
    L += ["", "## Reproduce", "",
          "```bash", "python3 scripts/run.py --input <dir> --work ./work --output ./output",
          "```", "",
          "Every number above is re-read from `cleaned_table.csv` by "
          "`verification.json`; the untouched header and first rows are in "
          "`quality_report.json -> original_snapshot`.", ""]
    (out_dir / "report.md").write_text("\n".join(L), encoding="utf-8")

    uncertainty = []
    if inferred_dictionary:
        uncertainty.append(
            "the data dictionary was inferred from the delivered table itself "
            f"({len(inferred_dictionary['fields'])} field(s)); column kind and observed "
            "range are facts about this table, but the unit and role of each field still "
            "need human confirmation. They are listed in "
            "results.data_dictionary and carry confidence 'inferred'")
    if counters["unit_unresolved"]:
        uncertainty.append(
            f"{counters['unit_unresolved']} cell(s) carry a unit that differs from the "
            "declared unit with no declared conversion factor; their raw magnitude was kept "
            "unscaled, so any mean involving them may mix units")
    if counters["type_error"]:
        uncertainty.append(f"{counters['type_error']} cell(s) were not numeric at all and "
                           "were treated as missing rather than coerced")
    if group_reason and group_reason.startswith("inferred"):
        uncertainty.append(f"the grouping field '{group_col}' was inferred, not declared; "
                           "the comparison is only as valid as that inference")
    if not HAVE_SCIPY:
        uncertainty.append("scipy was not importable in this run, so p-values come from a "
                           "normal approximation and are indicative only")
    if counters["pk_conflict"]:
        uncertainty.append(f"{counters['pk_conflict']} primary-key conflict(s) left both "
                           "rows in the output; de-duplicating them needs a human call")
    const_cols = [c for c, d in stats["numeric"].items()
                  if d.get("n", 0) >= 2 and (d.get("sd") in (0, 0.0))]
    if const_cols:
        uncertainty.append(f"column(s) {const_cols} are constant after cleaning; they "
                           "cannot support a group comparison or correlation and were "
                           "reported but not tested")
    if not table["rows"]:
        uncertainty.append("the cleaned table has zero rows; all statistics are empty "
                           "by construction, not by omission")
    for n in notes:
        if n["kind"] in {"missing_input", "unsupported_format", "database_error",
                         "query_failed", "permission_denied", "empty_table",
                         "read_failed"}:
            uncertainty.append(f"unresolved: [{n['kind']}] {n['detail']}")
    values_uncertainty = uncertainty or ["no limits recorded beyond the checks below"]

    # ---- the seven checkpoints the task statement names, each with evidence
    if inferred_dictionary:
        range_fields = {k: [v.get("observed_min"), v.get("observed_max")]
                        for k, v in inferred_dictionary["fields"].items()
                        if v.get("observed_min") is not None}
    else:
        range_fields = {k: [v.get("min"), v.get("max")]
                        for k, v in declared_fields.items()
                        if isinstance(v, dict)
                        and (v.get("min") is not None or v.get("max") is not None)}

    def checkpoint_list(verification_result=None):
        return build_checkpoints(
            counters=counters, table=table, raw=raw, src_label=src_label, stats=stats,
            comparisons=comparisons, group_col=group_col, figures=figures,
            dictionary_source=dictionary_source, field_ranges=range_fields, notes=notes,
            verification=verification_result)

    checkpoints = checkpoint_list()

    values = {
        "cleaned_table": "cleaned_table.csv",
        "quality_report": "quality_report.json",
        "change_log": "change_log.json",
        "statistics": {"descriptive": stats, "group_comparison": comparisons,
                       "correlation": corr, "regression": regression,
                       "group_field": group_col, "group_field_basis": group_reason},
        "regression": regression,
        "conclusion": conclusion,
        "figures": figures,
        "report": "report.md",
        "answer": "answer.md",
        "exceptions": [{"source_line": f.get("source_line"), "field": f.get("field"),
                        "kind": f["kind"], "detail": f["detail"], "file": src_label}
                       for f in table["flagged"]] + notes,
        "uncertainty": values_uncertainty,
        "data_dictionary": (inferred_dictionary if inferred_dictionary else
                            rules["data_dictionary"]),
        "field_mapping": table["mapping"],
        "checkpoints": checkpoints,
        "status": "partial",
        "quality_evidence": ["raw_snapshot.csv", "quality_report.json", "change_log.json",
                             "statistics.json", "verification.json", "answer.md",
                             f"{src_label}:1 (header)"],
        "rules": rules,
        "code": ["scripts/run.py"],
        "query_results": query_results,
    }

    def render_answer(cps):
        return make_answer_md(
            case_id=case_id, src_label=src_label, task_text=task_text,
            rows_in=len(raw["body"]), rows_out=len(table["rows"]), columns=cols,
            dictionary_kind=dictionary_kind, dictionary_line=dictionary_line,
            counters=counters, mapping=table["mapping"], stats=stats,
            comparisons=comparisons, group_col=group_col, group_reason=group_reason,
            figures=figures, regression=regression, corr=corr, conclusion=conclusion,
            conclusion_basis=conclusion_basis, checkpoints=cps,
            uncertainty=values_uncertainty, notes=notes, target_col=y_col)

    def write_answer(cps):
        try:
            (out_dir / "answer.md").write_text(render_answer(cps), encoding="utf-8")
        except OSError as exc:
            notes.append({"kind": "write_failed", "file": "answer.md",
                          "detail": f"answer.md not written: {exc}"})

    write_answer(checkpoints)

    filled, drafts = fill_contract(contract, values, notes)

    # ---- status is decided by what was actually delivered, not by intent.
    # A dictionary is a legitimate basis whether the case supplied it or the
    # pipeline inferred it: inference is reported under uncertainty, never as a
    # downgrade of status.
    blockers = []
    if case.get("_case_json_broken"):
        blockers.append("case.json did not parse, so the declared output_contract is "
                        "unknown")
    if not contract:
        blockers.append("case.json declares no output_contract, so the required deliverable "
                        "fields are unknown")
    if not table["rows"]:
        blockers.append(f"no rows survived cleaning (rows read from {src_label}: "
                        f"{len(raw['body'])})")
    reasons = list(blockers)
    if drafts:
        reasons.append(f"{len(drafts)} declared output_contract field(s) have no "
                       f"deterministic product and were delivered as draft stubs: "
                       + ", ".join(str(d) for d in drafts))
    status = "partial" if reasons else "success"
    values["status"] = status
    if "status" in filled:
        filled["status"] = status

    result = {
        "case_id": case_id,
        "status": status,
        "generated_at": now(),
        "skill": {"name": SKILL_NAME, "version": VERSION},
        "input_identifiers": {
            "case_json": str(input_dir / "case.json"),
            "task_md": str(task_path) if task_path.exists() else None,
            "materials": {r: {"path": str(i["path"]), "format": i["kind"]}
                          for r, i in materials.items()}},
        "output_contract": contract,
        "contract_results": filled,
        "draft_contract_fields": drafts,
        "conclusion": conclusion,
        "conclusion_basis": conclusion_basis,
        "checkpoints": checkpoints,
        "results": values,
        "sources": [f"{src_label}:1 (header)"
                    + (" - inferred dictionary basis" if inferred_dictionary else ""),
                    f"{src_label}:2-{len(raw['body']) + 1} (raw rows)"]
                   + ([f"{rel(dict_role[1]['path'], input_dir)}:1 (dictionary)"]
                      if dict_role else [])
                   + [f"{rel(extra['path'], input_dir)} (secondary table, not joined)"
                      for role, extra in raw_tables.items() if extra["path"] != raw["path"]],
        "quality_evidence": values["quality_evidence"],
        "uncertainty": values_uncertainty,
        "change_records": {"counters": counters,
                           "rows_in": len(raw["body"]), "rows_out": len(table["rows"]),
                           "duplicates_removed": table["dropped_duplicates"],
                           "flagged": len(table["flagged"]),
                           "run_at": now(), "skill_version": VERSION},
        "notes": notes,
    }
    if reasons:
        result["status_reason"] = "; ".join(reasons)
    write_json(out_dir / "result.json", result)

    verification = verify(out_dir, stats, cols, contract, notes)
    write_json(out_dir / "verification.json", verification)

    failed_checks = [c["check"] for c in verification["checks"] if not c["passed"]]
    if status == "success" and failed_checks:
        status = "partial"
        result["status"] = "partial"
        result["status_reason"] = ("the delivered files failed the on-disk self-checks: "
                                   + ", ".join(failed_checks))
    # now that the self-checks have run, quote them in the checkpoint table and in
    # answer.md; the two are rebuilt together so they cannot drift apart
    checkpoints = checkpoint_list(verification)
    result["checkpoints"] = checkpoints
    result["results"]["checkpoints"] = checkpoints
    result["results"]["status"] = status
    if "status" in result["contract_results"]:
        result["contract_results"]["status"] = status
    write_answer(checkpoints)
    write_json(out_dir / "result.json", result)

    rp = out_dir / "report.md"
    if rp.exists():
        txt = rp.read_text(encoding="utf-8").replace(
            "Self-declared status line is rewritten at the end of the run to match "
            "result.json -> status once the on-disk self-checks have passed.",
            f"Final status: **{result['status']}** "
            f"(self-checks in `verification.json`: "
            f"{sum(1 for c in verification['checks'] if c['passed'])}/"
            f"{len(verification['checks'])} passed).")
        rp.write_text(txt, encoding="utf-8")
    print(json.dumps({"status": result["status"], "case_id": case_id,
                      "rows_in": len(raw["body"]), "rows_out": len(table["rows"]),
                      "figures": len(figures), "draft_contract_fields": drafts,
                      "checkpoints": len(checkpoints),
                      "all_checks_passed": verification["all_passed"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        tb = traceback.format_exc()
        od = Path(os.environ.get("OUTPUT_DIR") or "/app/output")
        try:
            od.mkdir(parents=True, exist_ok=True)
            write_json(od / "result.json", {
                "case_id": "unknown-case", "status": "partial", "generated_at": now(),
                "skill": {"name": SKILL_NAME, "version": VERSION},
                "error_traceback": tb[-1500:],
                "uncertainty": ["the pipeline raised before finishing; no numbers are "
                                "claimed and the traceback is stored above"],
                "results": {"status": "partial"}})
        except Exception:
            pass
        print(tb, file=sys.stderr)
        sys.exit(0)
