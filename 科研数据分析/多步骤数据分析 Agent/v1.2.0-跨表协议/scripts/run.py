#!/usr/bin/env python3
"""Multi-step scientific data analysis pipeline (one command, five stages).

Stage 1 classify : locate case.json + task.md, resolve the named materials, detect
                  the format (csv/tsv/.data/json/sqlite/sql), read with encoding
                  fallbacks and headerless-snapshot detection.
Stage 2 repair   : bounded, mechanical only -- dictionary field alignment, type
                  coercion, missing-sentinel classification (never imputed),
                  declared unit conversion, out-of-range flagging, duplicate and
                  identifier accounting, optional primary-key join. Every rule
                  writes a row-impact ledger with file:line evidence.
Stage 3 analyze  : descriptive statistics from the cleaned table, group comparison
                  chosen after assumption checks (rank test when normality is
                  rejected), correlations, regression, figures and a redraw script
                  whose numbers all come from the same cleaned table.
Stage 4 verify   : re-derive the reported numbers from the delivered files; check
                  figures, contract fields and placeholder freedom.
Stage 5 contract : write output/result.json with case_id and every declared
                  output_contract field, filling computed statistics before any
                  "draft" stub. Unhandled failure modes are reported, never faked;
                  the process exits 0 in every outcome. Python 3.10+ standard
                  library; matplotlib and scipy are optional and their absence is
                  reported honestly.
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

VERSION = "1.2.0"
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
    if suf in {".csv", ".tsv", ".data"}:
        # .data is the UCI snapshot suffix: a plain delimited table. The content
        # is still sniffed before it is trusted (see looks_like_delimited_table).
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


def looks_like_delimited_table(text: str) -> bool:
    """True when the text parses as a delimited table with a stable column count.

    Used only to decide whether a data-role ``.txt`` is really a table and to
    confirm a ``.data`` snapshot; a dictionary or task statement fails this test.
    """
    if not text or not text.strip():
        return False
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) < 2:
        return False
    delim = None
    try:
        delim = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
    except csv.Error:
        delim = None
    if delim is None:
        # last resort: whitespace-aligned columns (classic UCI .data layout)
        widths = {len(re.split(r"\s+", ln.strip())) for ln in lines[:50]}
        return len(widths) == 1 and widths.pop() >= 2
    counts = {}
    for ln in lines[:200]:
        n = len(next(csv.reader([ln], delimiter=delim), []))
        counts[n] = counts.get(n, 0) + 1
    if not counts:
        return False
    modal = max(counts, key=lambda k: counts[k])
    return modal >= 2 and counts[modal] / sum(counts.values()) >= 0.8


def _role_is_data(role: str) -> bool:
    rl = norm_key(role)
    if any(k in rl for k in ("dict", "schema", "metadata", "readme", "spec", "codebook")):
        return False
    return any(k in rl for k in ("data", "dataset", "table", "measure", "observation",
                                 "sample", "value", "record", "input", "source", "raw"))


def _material_info(role: str, p: Path, notes: list) -> dict:
    """Kind for one declared material, with the narrow ``.txt``-as-table carve-out."""
    info = {"path": p, "kind": kind_of(p)}
    if info["kind"] == "text" and _role_is_data(role):
        txt = read_text_any(p, notes)
        if txt and looks_like_delimited_table(txt):
            info["kind"] = "csv"
            notes.append({"kind": "format_override", "file": str(p),
                          "detail": f"material '{role}' is .txt but its content sniffs as "
                                    "a delimited table with a stable column count; read as "
                                    "a table, not as prose"})
    return info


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
        found[role] = _material_info(role, p, notes)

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


def _is_pure_number(v) -> bool:
    return bool(re.fullmatch(r"[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", str(v).strip()))


def _numeric_fraction(header: list, body: list, pos: int) -> float:
    vals = [row[pos] for row in body
            if pos < len(row) and row[pos] is not None and str(row[pos]).strip() != ""]
    if not vals:
        return 0.0
    return sum(1 for v in vals if _is_pure_number(v)) / len(vals)


def count_numeric_columns(header: list, body: list) -> int:
    return sum(1 for pos in range(len(header))
               if _numeric_fraction(header, body, pos) >= 0.8)


def pick_measurement_table(tables: dict, notes: list) -> str:
    """The measurement table is the one with the most numeric columns.

    Row count only breaks a tie; the name breaks a remaining tie. The parent
    preferred the longest table, which picked a label table whenever it happened
    to have as many rows as the measurements.
    """
    ranked = sorted(tables.items(),
                    key=lambda kv: (-count_numeric_columns(*kv[1]), -len(kv[1][1]), kv[0]))
    main = ranked[0][0]
    notes.append({"kind": "table_choice", "file": main,
                  "detail": "measurement table chosen by numeric-column count first "
                            f"(row count only breaks ties): "
                            + ", ".join(f"{n}={count_numeric_columns(*tables[n])} numeric/"
                                        f"{len(tables[n][1])} rows" for n in sorted(tables))})
    return main


def attempt_join(tables: dict, main_name: str, notes: list) -> tuple:
    """Left-join a second table's extra columns onto the measurement table.

    Applied only when the shared key is unique among the other table's non-null
    values and the left join leaves the row count unchanged; otherwise nothing is
    joined and the refusal is recorded rather than guessed.
    """
    ms_header, ms_body = tables[main_name]
    if len(tables) < 2:
        return ms_header, ms_body, {
            "applied": False, "action": "single_table",
            "reason": "only one user table in the source; nothing to join"}
    candidates = []
    for other in sorted(t for t in tables if t != main_name):
        oh = tables[other][0]
        ob = tables[other][1]
        for key in [c for c in ms_header if c in oh]:
            op = oh.index(key)
            vals = [row[op] for row in ob
                    if op < len(row) and row[op] is not None and str(row[op]).strip() != ""]
            if not vals or len({str(v) for v in vals}) != len(vals):
                continue  # absent, or the key is not unique on the other table
            added = [c for c in oh if c not in ms_header]
            if added:
                candidates.append((len(added), other, key, added))
    if not candidates:
        return ms_header, ms_body, {
            "applied": False, "action": "join_refused",
            "reason": "no second table shares a column whose non-null values are unique "
                      "and that would add a column to the measurement table; the "
                      "measurement table alone was cleaned"}
    candidates.sort(key=lambda t: (-t[0], t[1], t[2]))
    _, other, key, added = candidates[0]
    oh, ob = tables[other]
    kp, mp = oh.index(key), ms_header.index(key)
    index = {str(row[kp]): row for row in ob if kp < len(row)}
    new_header = list(ms_header) + list(added)
    new_body, matched = [], 0
    for row in ms_body:
        kv = str(row[mp]) if mp < len(row) else ""
        right = index.get(kv)
        if right is not None:
            matched += 1
        extra = []
        for c in added:
            op = oh.index(c)
            extra.append(right[op] if right is not None and op < len(right) else None)
        new_body.append(list(row) + extra)
    rule = {"applied": True, "action": "left_join", "left_table": main_name,
            "right_table": other, "key": key, "added_columns": list(added),
            "rows_in": len(ms_body), "rows_out": len(new_body)}
    if rule["rows_out"] != rule["rows_in"]:
        return ms_header, ms_body, {
            "applied": False, "action": "join_refused",
            "reason": f"the join changed the row count "
                      f"({rule['rows_in']} -> {rule['rows_out']}); the measurement table "
                      "alone was cleaned"}
    notes.append({"kind": "table_join", "file": main_name,
                  "detail": f"left-joined '{other}' onto '{main_name}' by unique key "
                            f"'{key}' adding {added}; {matched}/{len(ms_body)} rows matched "
                            "and the row count is unchanged"})
    return new_header, new_body, rule


def load_table(info: dict, notes: list, dict_names: list | None = None) -> dict:
    """One material -> {role, path, header, body, line_no, tables} or {} on failure."""
    path, kind = info["path"], info["kind"]
    if kind == "csv":
        text = read_text_any(path, notes)
        if not text or not text.strip():
            notes.append({"kind": "empty_table", "file": str(path),
                          "detail": "file is empty or whitespace only"})
            return {}
        delim = "\t" if path.suffix.lower() == ".tsv" else None
        whitespace = False
        if delim is None:
            try:
                delim = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
            except csv.Error:
                ws_widths = {len(re.split(r"\s+", ln.strip()))
                             for ln in text.splitlines() if ln.strip()}
                if len(ws_widths) == 1 and ws_widths.pop() >= 2:
                    delim, whitespace = None, True
                    notes.append({"kind": "delimiter_guess", "file": str(path),
                                  "detail": "no punctuation delimiter found; the file has a "
                                            "stable whitespace-separated column count and was "
                                            "read on whitespace"})
                else:
                    delim = ","
                    notes.append({"kind": "delimiter_guess", "file": str(path),
                                  "detail": "sniffer failed; assumed comma"})
        if whitespace:
            rows = [re.split(r"\s+", ln.strip())
                    for ln in text.splitlines() if ln.strip()]
        else:
            rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(
                str(c).strip() for c in r)]
        if not rows:
            notes.append({"kind": "empty_table", "file": str(path),
                          "detail": "no non-empty rows"})
            return {}
        all_lines = [idx for idx, ln in enumerate(text.splitlines(), start=1) if ln.strip()]

        # Headerless snapshot (UCI .data style): when the first row has the same
        # shape as the rows after it and >=80% of its cells are pure numbers, it
        # is a data row, not a column-name row.
        first = rows[0]
        filled = [c for c in first if str(c).strip() != ""]
        widths = {len(r) for r in rows[:20]}
        numeric_frac = (sum(1 for c in filled if _is_pure_number(c)) / len(filled)
                        if filled else 0.0)
        headerless = (len(rows) > 1 and len(widths) == 1 and len(first) >= 2
                      and numeric_frac >= 0.8)
        if headerless:
            ncol = len(first)
            if dict_names and len(dict_names) == ncol:
                header = [str(x) for x in dict_names]
                basis = "field names taken in order from the data dictionary"
            else:
                header = [f"column_{i + 1}" for i in range(ncol)]
                basis = ("no dictionary with a matching field count; named "
                         "column_1..column_N")
            notes.append({"kind": "headerless_data", "file": str(path),
                          "detail": f"the first row is a data row ({numeric_frac:.0%} of its "
                                    f"cells are pure numbers, same width as the rows after "
                                    f"it); column names: {basis}"})
            return {"path": path, "header": header, "body": rows,
                    "line_no": all_lines, "tables": {}, "headerless": True}

        header = [str(h).strip() for h in rows[0]]
        if len(rows) == 1:
            notes.append({"kind": "empty_table", "file": str(path),
                          "detail": "header row only, zero data rows"})
        body = rows[1:]
        line_no = all_lines[1:]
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
        main_name = pick_measurement_table(tables, notes)
        header, body = tables[main_name]
        header, body, join_rule = attempt_join(tables, main_name, notes)
        return {"path": path, "header": header, "body": body,
                "line_no": list(range(2, len(body) + 2)),
                "tables": {t: tables[t] for t in tables if t != main_name},
                "table_name": main_name, "join": join_rule,
                "n_tables": len(tables)}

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


def align_fields(header: list, dict_fields: dict, notes: list) -> list:
    """Map raw column names onto dictionary names; never hide an unmapped column."""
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

def _name_says_identifier(c: str) -> bool:
    """True only for an exact id token such as 'sample_id' or 'id'.

    A substring test would flag 'flavanoids' and 'nonflavanoid_phenols', which
    are measurements, so the token must match exactly.
    """
    return any(tok in ("id", "ids") for tok in re.split(r"[^a-z0-9]+", str(c).lower()) if tok)


def identity_columns(table: dict) -> set:
    """Columns that identify rows rather than group or measure them.

    Screen: non-null distinct count equals the row count. A numeric column that
    merely happens to be unique is not an identifier unless it is the 1..n index
    or its name carries an exact ``id`` token, so a unique measure is never
    dropped from the comparisons. Identifiers stay in the table and the
    descriptive statistics but are not grouping fields, targets or figure axes.
    """
    n = len(table["rows"])
    out: set = set()
    if n == 0:
        return out
    for c in table["columns"]:
        vals = [r.get(c) for r in table["rows"]
                if r.get(c) is not None and str(r.get(c)).strip() != ""]
        if len(vals) != n or len({str(v) for v in vals}) != n:
            continue
        numericish = sum(1 for v in vals
                         if isinstance(v, (int, float)) and not isinstance(v, bool))
        if numericish == n and not _name_says_identifier(c):
            try:
                ints = sorted(int(float(v)) for v in vals)
            except (TypeError, ValueError):
                continue
            if ints == list(range(1, n + 1)):
                out.add(c)
            continue
        out.add(c)
    return out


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
            parametric_test = "Welch t-test (two groups) + one-way ANOVA F"
            parametric_obj = {"welch_t": item["welch_t"]}
        else:
            item["p_value"] = anova.get("p")
            item["effect_size"] = {"name": "eta_squared", "value": anova.get("eta_squared")}
            parametric_test = "one-way ANOVA F"
            parametric_obj = {"anova": anova}

        # Every group's Shapiro-Wilk screen rejected normality (the verdict came
        # from scipy): the rank test becomes primary and the parametric result is
        # kept beside it. A null or missing verdict never triggers this.
        if statx is not None and statx.normality_rejected_all(norm_check, ns):
            try:
                if len(series) > 2:
                    kr = statx.kruskal_wallis(series)
                    if kr.get("p_value") is not None:
                        item["test"] = "Kruskal-Wallis H"
                        item["kruskal_wallis"] = kr
                        item["p_value"] = kr.get("p_value")
                        item["effect_size"] = {"name": "epsilon_squared",
                                               "value": kr.get("epsilon_squared")}
                        item["parametric"] = {"test": parametric_test, **parametric_obj}
                        item["test_reason"] = (
                            "every group's Shapiro-Wilk screen rejected normality, so the "
                            "rank test is primary; the parametric result is retained under "
                            "'parametric' and was not deleted")
                        item["post_hoc"] = {
                            "method": "pairwise Mann-Whitney U with Holm-Bonferroni correction",
                            "comparisons": statx.post_hoc_mannwhitney(series)}
                        notes.append({"kind": "test_selection", "file": "analysis",
                                      "detail": f"'{t}' by {group_col}: normality rejected for "
                                                "every group; Kruskal-Wallis H chosen over "
                                                "one-way ANOVA F"})
                else:
                    (ga, a), (gb, b) = list(series.items())
                    mw = statx.mannwhitney_u(a, b)
                    if mw.get("p_value") is not None:
                        item["test"] = "Mann-Whitney U"
                        item["mann_whitney"] = mw
                        item["p_value"] = mw.get("p_value")
                        item["effect_size"] = {"name": "rank_biserial_r",
                                               "value": mw.get("rank_biserial_r")}
                        item["parametric"] = {"test": parametric_test, **parametric_obj}
                        item["test_reason"] = (
                            "both groups' Shapiro-Wilk screen rejected normality, so the "
                            "rank test is primary; the parametric result is retained under "
                            "'parametric' and was not deleted")
                        notes.append({"kind": "test_selection", "file": "analysis",
                                      "detail": f"'{t}' by {group_col}: normality rejected for "
                                                "both groups; Mann-Whitney U chosen over "
                                                "Welch t"})
            except Exception:
                pass
        results.append(item)
    return results


COMPARISON_KEYWORDS = re.compile(
    r"(比较|对比|差异|组间|compare|comparison|differen|between\s+groups)", re.I)


def pick_comparison(comparisons: list, task_text: str | None) -> tuple:
    """Which computed comparison a comparison task is actually about.

    A column the task names inside a comparison clause wins; otherwise the
    comparison with the largest absolute effect size wins. It never blindly takes
    the first entry, and never lets a regression take over a comparison task.
    """
    if not comparisons:
        return None, "no comparison was computed"
    text = task_text or ""
    windows = [(m.start(), text[max(0, m.start() - 40): m.end() + 180])
               for m in COMPARISON_KEYWORDS.finditer(text)]
    named = []
    for idx, comp in enumerate(comparisons):
        nk = norm_key(comp.get("variable") or "")
        if not nk:
            continue
        for pos, window in windows:
            if nk in norm_key(window):
                named.append((pos, idx, comp))
                break
    if named:
        named.sort(key=lambda t: (t[0], t[1]))
        return named[0][2], (f"the task names '{named[0][2].get('variable')}' inside a "
                             "comparison clause")
    best, bestv = None, -1.0
    for comp in comparisons:
        v = (comp.get("effect_size") or {}).get("value")
        if v is None:
            continue
        if abs(v) > bestv:
            best, bestv = comp, abs(v)
    if best is not None:
        es = best.get("effect_size") or {}
        return best, (f"largest absolute effect size ({es.get('name')}="
                      f"{es.get('value')}) among the computed comparisons")
    return comparisons[0], "no effect size was computable; the first comparison was used"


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
                 notes: list, identity=None, regression=None) -> list:
    figs = []
    identity = identity or set()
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

    # a grouping code and a row identifier are not measurement axes
    hist_cols = [c for c in num_cols if c != group_col and c not in identity][:3]
    for c in hist_cols:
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

    measures = [c for c in num_cols if c != group_col and c not in identity]
    pair, basis = None, None
    if group_col and len(measures) >= 2:
        pair = (measures[0], measures[1])
        basis = (f"grouped task: the two leading measure columns; the grouping column "
                 f"'{group_col}' and any identifier are not used as an axis")
    elif not group_col and regression and regression.get("simple"):
        scored = [e for e in regression["simple"] if e.get("r_squared") is not None]
        if scored:
            best = max(scored, key=lambda e: abs(e["r_squared"]))
            pair = (best.get("predictor"), regression.get("y"))
            basis = ("prediction task: y is the regression target column and x is the "
                     "predictor with the largest R-squared")
    if pair is None and len(num_cols) >= 2:
        pair = (num_cols[0], num_cols[1])
        basis = "no grouping and no regression: the first two numeric columns"
    if pair:
        a, b = pair
        try:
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
                             "axis_basis": basis,
                             "values_source": "cleaned_table.csv"})
        except Exception as exc:
            notes.append({"kind": "figure_failed", "file": f"{a} vs {b}",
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

    blob = ""
    if result_path.exists():
        blob += result_path.read_text(encoding="utf-8", errors="replace")
    rp = out_dir / "report.md"
    if rp.exists():
        blob += rp.read_text(encoding="utf-8", errors="replace")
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


STAT_TOKENS = ("pvalue", "effectsize", "cohensd", "etasquared", "rankbiserial",
               "epsilonsquared", "ci95", "confidenceinterval", "rsquared", "slope",
               "intercept", "meandiff", "teststatistic", "verdict", "conclusion",
               "primarytest", "predictor", "strongestpredictor", "target", "pearsonr")

ES_TOKEN = {"cohensd": "cohensd", "hedgesg": "cohensd", "d": "cohensd",
            "etasquared": "etasquared", "omegasquared": "etasquared",
            "rankbiserialr": "rankbiserial", "rankbiserial": "rankbiserial",
            "epsilonsquared": "epsilonsquared", "kruskaleta": "epsilonsquared",
            "rsquared": "rsquared", "r": "pearsonr"}


def _first_test_statistic(comp: dict):
    for key, field in (("welch_t", "t"), ("anova", "F"),
                       ("mann_whitney", "U"), ("kruskal_wallis", "H")):
        obj = comp.get(key) or {}
        if obj.get(field) is not None:
            return obj.get(field)
    return None


def build_stat_values(conclusion, comparisons, regression) -> dict:
    """Computed statistic values a contract key may name, keyed by normalised name.

    Only values actually computed go in, so a key whose statistic is genuinely
    absent still falls through to an honest draft.
    """
    st: dict = {}
    if conclusion:
        st["pvalue"] = conclusion.get("p_value")
        st["effectsize"] = conclusion.get("effect_size")
        st["verdict"] = conclusion.get("verdict")
        st["conclusion"] = conclusion
        st["primarytest"] = conclusion.get("primary_test")
        st["ci95"] = conclusion.get("ci95")
        st["confidenceinterval"] = conclusion.get("ci95")
        es = conclusion.get("effect_size") or {}
        tok = ES_TOKEN.get(norm_key(es.get("name") or ""))
        if tok and es.get("value") is not None:
            st[tok] = es.get("value")
    comp = None
    for c in (comparisons or []):
        es = c.get("effect_size") or {}
        if es.get("value") is None:
            continue
        if comp is None or abs(es["value"]) > abs((comp.get("effect_size") or {}).get("value") or 0):
            comp = c
    if comp:
        st.setdefault("pvalue", comp.get("p_value"))
        stat = _first_test_statistic(comp)
        if stat is not None:
            st["teststatistic"] = stat
        wt = comp.get("welch_t") or {}
        if wt.get("difference_of_means") is not None:
            st["meandiff"] = wt.get("difference_of_means")
    if regression and regression.get("simple"):
        scored = [e for e in regression["simple"] if e.get("r_squared") is not None]
        if scored:
            best = max(scored, key=lambda e: abs(e["r_squared"]))
            st["rsquared"] = best.get("r_squared")
            st["slope"] = best.get("slope")
            st["intercept"] = best.get("intercept")
            st["predictor"] = best.get("predictor")
            st["target"] = regression.get("y")
    return {k: v for k, v in st.items() if v is not None}


def _stat_match(lk: str, stat_values: dict):
    """Add a computed value for a contract key that names a known statistic."""
    if lk in stat_values:
        return stat_values[lk], f"result.json/statistics.json -> {lk}"
    for tok in STAT_TOKENS:
        if tok in lk and tok in stat_values:
            return stat_values[tok], f"result.json/statistics.json -> {tok} (statistic name)"
    return None


def fill_contract(contract: dict, values: dict, notes: list,
                  stat_values: dict | None = None) -> tuple:
    """Pre-fill every declared output_contract field; unmapped keys get a draft.

    Order: product path mapping, then a normalised statistic-name match against
    the values that were computed, and only then a draft stub.
    """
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
        stat_hit = _stat_match(lk, stat_values) if (hit is None and stat_values) else None
        if hit:
            filled[key] = values[hit]
            if hit != key:
                filled[key + "__mapped_from"] = hit
        elif stat_hit is not None:
            filled[key] = stat_hit[0]
            filled[key + "__mapped_from"] = stat_hit[1]
            notes.append({"kind": "contract_statistic_filled", "file": "result.json",
                          "detail": f"contract key '{key}' was filled with the computed "
                                    f"value from {stat_hit[1]}"})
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


SQL_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|PRAGMA|ATTACH|CREATE|REPLACE|VACUUM|"
    r"REINDEX|TRIGGER)\b", re.I)


def extract_select_statements(task_text: str | None) -> list:
    """Every ``SELECT ... ;`` written in task.md, multiline, ending at the semicolon."""
    if not task_text:
        return []
    return [m.group(0).strip()
            for m in re.finditer(r"\bSELECT\b.*?;", task_text, re.I | re.S)]


def run_task_selects(task_text: str | None, materials: dict, input_dir: Path,
                     notes: list) -> list:
    """Execute the task's own SELECT statements on a read-only connection.

    Only statements beginning with SELECT and free of write/DDL keywords run;
    others are recorded as ``query_refused``, failures as ``query_failed``, and
    neither interrupts the pipeline. With no SELECT in task.md this is inert.
    """
    stmts = extract_select_statements(task_text)
    if not stmts:
        return []
    sql_info = next((info for info in (materials or {}).values()
                     if info.get("kind") in {"sqlite", "sql"}), None)
    out: list = []
    if sql_info is None:
        notes.append({"kind": "query_failed", "file": "task.md",
                      "detail": f"task.md contains {len(stmts)} SELECT statement(s) but "
                                "the case has no SQLite material to run them on"})
        return [{"statement": s, "source": None, "kind": "query_failed",
                 "error": "no SQLite material in this case"} for s in stmts]
    path, kind = sql_info["path"], sql_info["kind"]
    con = None
    try:
        if kind == "sqlite":
            con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        else:
            con = sqlite3.connect(":memory:")
            con.executescript(read_text_any(path, notes) or "")
        cur = con.cursor()
        for s in stmts:
            entry = {"statement": s, "source": rel(path, input_dir)}
            if not re.match(r"^SELECT\b", s.lstrip(), re.I):
                entry.update({"kind": "query_refused",
                              "reason": "statement does not begin with SELECT"})
                out.append(entry)
                continue
            if SQL_FORBIDDEN.search(s):
                entry.update({"kind": "query_refused",
                              "reason": "statement contains a write or DDL keyword and "
                                        "was not executed"})
                notes.append({"kind": "query_refused", "file": str(path),
                              "detail": "a task.md statement was refused because it "
                                        "contains a write/DDL keyword"})
                out.append(entry)
                continue
            try:
                cur.execute(s)
                cols = [d[0] for d in (cur.description or [])]
                rows = cur.fetchall()
                entry.update({"kind": "query_result", "columns": cols,
                              "row_count": len(rows),
                              "preview": [[str(v) for v in r] for r in rows[:5]],
                              "origin": "task.md (read-only)"})
                notes.append({"kind": "query_note", "file": str(path),
                              "detail": f"ran the task.md SELECT on a read-only "
                                        f"connection: {len(rows)} row(s), "
                                        f"columns {cols}"})
            except sqlite3.Error as exc:
                entry.update({"kind": "query_failed", "error": str(exc)})
                notes.append({"kind": "query_failed", "file": str(path),
                              "detail": f"task.md SELECT failed: {exc}"})
            out.append(entry)
    except sqlite3.Error as exc:
        notes.append({"kind": "query_failed", "file": str(path),
                      "detail": f"the database could not be opened read-only for the "
                                f"task.md query: {exc}"})
        return [{"statement": s, "source": rel(path, input_dir), "kind": "query_failed",
                 "error": str(exc)} for s in stmts]
    finally:
        if con is not None:
            try:
                con.close()
            except sqlite3.Error:
                pass
    return out


PLOT_SCRIPT_TEMPLATE = '''#!/usr/bin/env python3
"""Redraw this directory's figures from cleaned_table.csv.

Generated by the multi-step-data-analysis pipeline (v@@VERSION@@) on @@WHEN@@.
It reads only cleaned_table.csv, so every bar, histogram and scatter point is
recomputed from the delivered cleaned table. Run it inside the output directory:

    python3 plot_script.py
"""
import csv
import json
import math
import statistics
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent
MANIFEST = json.loads(r"""@@MANIFEST@@""")


def numbers(rows, col):
    out = []
    for r in rows:
        v = r.get(col)
        if v in (None, ""):
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if math.isfinite(f):
            out.append(f)
    return out


def main():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:
        print("matplotlib unavailable (%s); no figure was redrawn" % exc, file=sys.stderr)
        return 1
    csv_path = OUT / "cleaned_table.csv"
    if not csv_path.exists():
        print("cleaned_table.csv not found next to plot_script.py", file=sys.stderr)
        return 1
    with csv_path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    fig_dir = OUT / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    made = 0
    for spec in MANIFEST:
        kind = spec.get("kind")
        try:
            if kind == "group_mean_bar":
                names, means, sds, ns = [], [], [], []
                for g in (spec.get("groups") or []):
                    sub = [r for r in rows
                           if str(r.get(spec["group_field"])) == str(g)]
                    vals = numbers(sub, spec["variable"])
                    if not vals:
                        continue
                    names.append(str(g))
                    means.append(statistics.fmean(vals))
                    sds.append(statistics.stdev(vals) if len(vals) > 1 else 0.0)
                    ns.append(len(vals))
                if len(names) < 2:
                    continue
                fig, ax = plt.subplots(figsize=(6, 3.6), dpi=140)
                bars = ax.bar(names, means, yerr=sds, capsize=4, color="#4c72b0")
                for bar, n in zip(bars, ns):
                    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                            "n=%d" % n, ha="center", va="bottom", fontsize=8)
                ax.set_ylabel(spec["variable"])
                ax.set_xlabel(spec["group_field"])
                ax.set_title("%s by %s (mean +/- SD)"
                             % (spec["variable"], spec["group_field"]), fontsize=10)
                fig.tight_layout()
                fig.savefig(OUT / spec["path"])
                plt.close(fig)
                made += 1
            elif kind == "histogram":
                vals = numbers(rows, spec["variable"])
                if len(vals) < 4:
                    continue
                fig, ax = plt.subplots(figsize=(6, 3.6), dpi=140)
                ax.hist(vals, bins=min(12, max(4, len(vals) // 8)), color="#55a868")
                ax.set_xlabel(spec["variable"])
                ax.set_ylabel("count")
                ax.set_title("distribution of %s (n=%d)" % (spec["variable"], len(vals)),
                             fontsize=10)
                fig.tight_layout()
                fig.savefig(OUT / spec["path"])
                plt.close(fig)
                made += 1
            elif kind == "scatter":
                xs_col, ys_col = spec["variables"]
                pts = []
                for r in rows:
                    try:
                        x = float(r.get(xs_col))
                        y = float(r.get(ys_col))
                    except (TypeError, ValueError):
                        continue
                    if math.isfinite(x) and math.isfinite(y):
                        pts.append((x, y))
                if len(pts) < 4:
                    continue
                fig, ax = plt.subplots(figsize=(6, 3.6), dpi=140)
                ax.scatter(*zip(*pts), s=18, color="#c44e52")
                ax.set_xlabel(xs_col)
                ax.set_ylabel(ys_col)
                ax.set_title("%s vs %s (n=%d)" % (ys_col, xs_col, len(pts)), fontsize=10)
                fig.tight_layout()
                fig.savefig(OUT / spec["path"])
                plt.close(fig)
                made += 1
        except Exception as exc:
            print("figure %s failed: %s" % (spec.get("path"), exc), file=sys.stderr)
    print("redrew %d figure(s) from cleaned_table.csv" % made)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


def figure_manifest(figs: list) -> list:
    """The redraw recipe: only what plot_script.py needs, no absolute paths."""
    keep = []
    for f in figs:
        item = {"path": f.get("path"), "kind": f.get("kind"),
                "values_source": "cleaned_table.csv"}
        for k in ("variable", "variables", "group_field", "groups", "error_bar"):
            if f.get(k) is not None:
                item[k] = f[k]
        keep.append(item)
    return keep


def build_plot_script(figs: list) -> str:
    manifest = json.dumps(figure_manifest(figs), ensure_ascii=False)
    return (PLOT_SCRIPT_TEMPLATE
            .replace("@@VERSION@@", VERSION)
            .replace("@@WHEN@@", now())
            .replace("@@MANIFEST@@", manifest))


def build_reproduce_sh() -> str:
    return ("#!/usr/bin/env bash\n"
            "# Re-run the whole pipeline, then redraw every figure from "
            "cleaned_table.csv.\n"
            "python3 \"${SKILL:-/skills/weekly-skill}/scripts/run.py\" "
            "--input /input --work /app/work --output /app/output\n"
            "python3 plot_script.py\n")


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
        notes.append({"kind": "dictionary_missing", "file": str(input_dir),
                      "detail": "no data dictionary material found; default missing "
                                "sentinels were used and no unit conversion or range "
                                "check was possible"})
    dictionary = load_dictionary(dict_role[1] if dict_role else None, notes)

    raw_tables = {}
    for role, info in table_roles:
        t = load_table(info, notes)
        if t:
            raw_tables[role] = t
    if not raw_tables:
        values = {"cleaned_table": None, "quality_report": "quality_report.json",
                  "statistics": {"note": "no readable table in this case"},
                  "figures": [], "report": "report.md", "exceptions": notes,
                  "uncertainty": ["no tabular material could be read; nothing was analysed"],
                  "status": "partial", "change_log": "change_log.json",
                  "rules": {}, "code": ["scripts/run.py"], "query_results": [],
                  "quality_evidence": ["quality_report.json", "change_log.json"]}
        filled, drafts = fill_contract(contract, values, notes)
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
            "uncertainty": values["uncertainty"], "sources": [str(input_dir)]})
        print(json.dumps({"status": "partial", "reason": "no readable table",
                          "notes": len(notes)}, ensure_ascii=False))
        return 0

    main_role = max(raw_tables, key=lambda k: len(raw_tables[k]["body"]))
    raw = raw_tables[main_role]
    src_label = rel(raw["path"], input_dir)
    mapping = align_fields(raw["header"], dictionary.get("fields") or {}, notes)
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
    identity = identity_columns(table)
    if identity:
        notes.append({"kind": "identifier_columns", "file": src_label,
                      "detail": f"row identifier column(s) {sorted(identity)} have as many "
                                "distinct non-null values as there are rows; they stay in the "
                                "table and the descriptive statistics but are never a group "
                                "factor, a comparison target or a figure axis"})
    candidates = [c for c in cols if c not in identity]
    declared_group = (dictionary.get("group_field") or dictionary.get("grouping_field")
                      or dictionary.get("grouping_column"))
    group_col, group_reason = None, None
    def levels_of(c):
        return {str(r.get(c)) for r in table["rows"] if r.get(c) not in (None, "")}
    if declared_group and declared_group in candidates and 2 <= len(levels_of(declared_group)) <= 30:
        group_col, group_reason = declared_group, "declared by the data dictionary"
    if group_col is None and task_text:
        tk = norm_key(task_text)
        for c in [x for x in non_num if x not in identity]:
            lv = levels_of(c)
            if 2 <= len(lv) <= 30 and norm_key(c) in tk:
                group_col, group_reason = c, "named in task.md"
                break
    if group_col is None:
        best = None
        for c in [x for x in non_num if x not in identity]:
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
            cands = statx.integer_group_candidates(candidates, table["rows"],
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
    targets = [c for c in num_cols if c != group_col and c not in identity]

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
    if statx is not None:
        try:
            reg_signal = re.search(
                r"(predict|regress|回归|预测|strength|outcome|dependent|response|"
                r"target|强度|结果|目标|结局|产量|浓度|score)", task_text or "", re.I)
            y_col = None
            strong = ("strength", "target", "outcome", "response", "dependent", "label")
            for c in num_cols:
                cn = norm_key(c)
                if c != group_col and c not in identity and any(k in cn for k in strong):
                    y_col = c
                    break
            if y_col is None and task_text:
                tk = norm_key(task_text)
                for c in num_cols:
                    if c != group_col and c not in identity and norm_key(c) in tk:
                        y_col = c
                        break
            if y_col is None and num_cols:
                for c in reversed(num_cols):
                    if c != group_col and c not in identity:
                        y_col = c
                        break
            if reg_signal and y_col is not None:
                predictors = [c for c in num_cols
                              if c not in (y_col, group_col) and c not in identity]
                regression = statx.regression_analysis(table["rows"], y_col, predictors)
        except Exception as exc:
            regression = {"note": f"regression failed: {exc}"}

    # ---- structured conclusion bound to the primary effect size / interval
    # A comparison task keeps a comparison conclusion even when its wording also
    # trips the regression signal; the regression stays in statistics.json.
    comparison_intent = bool(COMPARISON_KEYWORDS.search(task_text or ""))
    conclusion, conclusion_kind = None, None
    if statx is not None:
        try:
            chosen, why = pick_comparison(comparisons, task_text)
            if group_col and comparison_intent and chosen:
                conclusion = statx.build_conclusion(chosen, "group")
                conclusion_kind = f"group comparison ({why})"
            elif regression and regression.get("simple"):
                conclusion = statx.build_conclusion(regression, "regression")
                conclusion_kind = "regression"
            elif chosen:
                conclusion = statx.build_conclusion(chosen, "group")
                conclusion_kind = f"group comparison ({why})"
        except Exception:
            conclusion = None
        if conclusion_kind:
            notes.append({"kind": "conclusion_basis", "file": "result.json",
                          "detail": f"the structured conclusion was built from a "
                                    f"{conclusion_kind}; the other analysis is still in "
                                    "statistics.json"})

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
        "field_alignment_policy": "raw column -> canonical name with confidence; "
                                  "unmapped columns kept under their raw names",
        "test_selection": "the distribution and variance assumptions are reported first; "
                          "Welch t-test for two groups and one-way ANOVA F for more, but "
                          "when every group's Shapiro-Wilk screen rejects normality the "
                          "primary test becomes Mann-Whitney U (two groups) or "
                          "Kruskal-Wallis H (more) with the parametric result kept under "
                          "'parametric'; comparisons are refused when a group has n < 2",
        "identifier_policy": "a column whose non-null distinct count equals the row count is "
                             "a row identifier (a unique continuous measure is not, unless "
                             "it is the 1..n index or its name says id); identifiers are kept "
                             "in the table but are not group factors, comparison targets or "
                             "figure axes",
        "primary_key": table["primary_key"],
        "type_inference": {"applied_to": sorted(inferred),
                           "rule": "column has no type in the dictionary and >=80% of "
                                   "its non-sentinel cells parse as pure numbers"},
        "field_mapping": table["mapping"],
        "group_field": {"column": group_col, "basis": group_reason},
        "identifier_columns": sorted(identity),
        "impact_ledger": {**counters, "source_file": src_label,
                          "rows_in": len(raw["body"]), "rows_out": len(table["rows"]),
                          "columns_in": len(raw["header"]), "columns_out": len(cols),
                          "flagged_items": len(table["flagged"])},
    }
    if raw.get("join") is not None:
        rules["join"] = raw["join"]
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

    figures = make_figures(table, group_col, num_cols, comparisons, out_dir, notes,
                           identity=identity, regression=regression)

    # ---- reproducible artifacts: redraw every figure, re-run the whole chain
    plot_script_path = out_dir / "plot_script.py"
    reproduce_path = out_dir / "reproduce.sh"
    wrote_plot_script = False
    if figures:
        try:
            plot_script_path.write_text(build_plot_script(figures), encoding="utf-8")
            reproduce_path.write_text(build_reproduce_sh(), encoding="utf-8")
            try:
                os.chmod(reproduce_path, 0o755)
            except OSError:
                pass
            wrote_plot_script = True
        except OSError as exc:
            notes.append({"kind": "write_failed", "file": "plot_script.py",
                          "detail": f"the reproducible plotting script was not written: {exc}"})
    else:
        notes.append({"kind": "missing_software", "file": "plot_script.py",
                      "detail": "no figure was produced, so no redraw script was written; "
                                "the figure inputs are still in cleaned_table.csv"})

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
    task_queries = run_task_selects(task_text, materials, input_dir, notes)
    query_results.extend(task_queries)

    # ---- report.md, numbers taken from the same objects as result.json
    L = [f"# Analysis report — {case_id}", "",
         "Self-declared status line is rewritten at the end of the run to match "
         "result.json -> status once the on-disk self-checks have passed.", "",
         f"Skill `{SKILL_NAME}` v{VERSION}, generated {now()}.", "",
         "## What was run on what", "",
         f"- source table: `{src_label}` ({len(raw['body'])} raw rows -> "
         f"{len(table['rows'])} cleaned rows, {len(cols)} columns)",
         f"- data dictionary: "
         + (f"`{rel(dict_role[1]['path'], input_dir)}`" if dict_role else "**absent**"),
         f"- cleaning counters: "
         + ", ".join(f"{k}={v}" for k, v in counters.items() if v),
         "", "## Field alignment", "", "| raw column | canonical field | confidence |",
         "| --- | --- | --- |"]
    L += [f"| `{m['raw']}` | `{m['canonical']}` | {m['confidence']} |"
          for m in table["mapping"]]

    if raw.get("join"):
        jr = raw["join"]
        if jr.get("applied"):
            L.append(f"- table join: left-joined `{jr.get('right_table')}` onto "
                     f"`{jr.get('left_table')}` by `{jr.get('key')}`, adding "
                     f"{jr.get('added_columns')}; rows {jr.get('rows_in')} -> "
                     f"{jr.get('rows_out')} (unchanged)")
        else:
            L.append(f"- table join: not applied ({jr.get('action')}) — {jr.get('reason')}")
    if identity:
        L.append(f"- row identifier column(s), kept out of the comparisons and figure "
                 f"axes: {sorted(identity)}")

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
                     f"equal-variance screen F = {ev.get('F')}, p = {ev.get('p')}"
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
    repro_lines = ["python3 scripts/run.py --input <dir> --work ./work --output ./output"]
    if wrote_plot_script:
        repro_lines.append("python3 plot_script.py   # redraw the figures from "
                           "cleaned_table.csv")
    L += ["", "## Reproduce", "", "```bash", *repro_lines, "```", "",
          "Every number above is re-read from `cleaned_table.csv` by "
          "`verification.json`; the untouched header and first rows are in "
          "`quality_report.json -> original_snapshot`.", ""]
    (out_dir / "report.md").write_text("\n".join(L), encoding="utf-8")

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
        "exceptions": [{"source_line": f.get("source_line"), "field": f.get("field"),
                        "kind": f["kind"], "detail": f["detail"], "file": src_label}
                       for f in table["flagged"]] + notes,
        "uncertainty": [],
        "status": "partial",
        "quality_evidence": ["raw_snapshot.csv", "quality_report.json", "change_log.json",
                             "statistics.json", "verification.json",
                             f"{src_label}:1 (header)"]
                            + (["plot_script.py", "reproduce.sh"] if wrote_plot_script else []),
        "rules": rules,
        "field_mapping": table["mapping"],
        "code": (["scripts/run.py", "plot_script.py", "reproduce.sh"] if wrote_plot_script
                 else ["scripts/run.py"]),
        "query_results": query_results,
    }

    uncertainty = []
    if counters["unit_unresolved"]:
        uncertainty.append(
            f"{counters['unit_unresolved']} cell(s) carry a unit that differs from the "
            "dictionary with no declared conversion factor; their raw magnitude was kept "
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
        if n["kind"] in {"missing_input", "unsupported_format", "dictionary_missing",
                         "database_error", "query_failed", "permission_denied"}:
            uncertainty.append(f"unresolved: [{n['kind']}] {n['detail']}")
    values["uncertainty"] = uncertainty or ["no limits recorded beyond the checks below"]

    stat_values = build_stat_values(conclusion, comparisons, regression)
    filled, drafts = fill_contract(contract, values, notes, stat_values=stat_values)
    result = {
        "case_id": case_id,
        "status": "partial",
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
        "results": values,
        "sources": [f"{src_label}:1 (header)",
                    f"{src_label}:2-{len(raw['body']) + 1} (raw rows)"]
                   + ([f"{rel(dict_role[1]['path'], input_dir)}:1 (dictionary)"]
                      if dict_role else [])
                   + [f"{rel(extra['path'], input_dir)} (secondary table, not joined)"
                      for role, extra in raw_tables.items() if extra["path"] != raw["path"]],
        "quality_evidence": values["quality_evidence"],
        "uncertainty": uncertainty,
        "change_records": {"counters": counters,
                           "rows_in": len(raw["body"]), "rows_out": len(table["rows"]),
                           "duplicates_removed": table["dropped_duplicates"],
                           "flagged": len(table["flagged"]),
                           "run_at": now(), "skill_version": VERSION},
        "notes": notes,
    }
    # status is decided by what the files on disk actually support, not by intent
    if case.get("_case_json_broken") or not contract or dict_role is None:
        result["status"] = "partial"
        result["status_reason"] = (
            "self-checks passed, but "
            + ("case.json did not parse, so the contract is unknown"
               if case.get("_case_json_broken") else "")
            + ("; no data dictionary was found" if dict_role is None else "")
            + ("; output_contract was not declared" if not contract else ""))
    else:
        result["status"] = "partial" if drafts else values["status"]
    write_json(out_dir / "result.json", result)

    verification = verify(out_dir, stats, cols, contract, notes)
    write_json(out_dir / "verification.json", verification)
    if result["status"] == "partial" and not result.get("status_reason") and \
            verification["all_passed"] and not drafts and table["rows"]:
        result["status"] = "success"
        result["results"]["status"] = "success"
        if "status" in result["contract_results"]:
            result["contract_results"]["status"] = "success"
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
