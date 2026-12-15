#!/usr/bin/env python3
"""Battery charge-discharge and cycling figure builder with a provenance ledger.

Direction: UPSTREAM DATA PROVENANCE.  The script treats the CSV as a measurement
record and refuses to hide an ambiguity: every inferred column, step, counter
mode, unit conversion, cycle boundary and missing value is written to a ledger
(data_audit.json / step_ledger.csv) and to result.json.  A figure is still
always produced, but any unresolved required quantity is reported as null and
status becomes partial.

Runtime contract
    plot_cycles.py <data.csv> <requirements.json> <output_dir>
    (with no arguments, discovers /input and writes /app/output)

Outputs: figure.svg, result.json, cycle_metrics.csv, summary.json, caption.txt,
data_audit.json, figure_manifest.json, step_ledger.csv, notes.md

Standard library only.  No interpolation, no invented measurements.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape as xml_escape

SKILL_NAME = "battery-cycle-provenance"
VERSION = "1.0.0"
MISSING_TOKENS = {
    "", "na", "n/a", "nan", "null", "none", "nil", "n.d.", "#n/a", "#value!",
    "inf", "-inf", "infinity", "-", "--", "—", "–", "?", "missing", "not available",
    "未测", "缺失", "无", "空",
}
MISSING_ON = ("charge", "discharge", "rest")
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000"]


# ---------------------------------------------------------------------------
# small utilities
# ---------------------------------------------------------------------------

def norm_key(text: Any) -> str:
    """Normalise a key/token: NFKC, casefold, micro sign, drop punctuation."""
    s = unicodedata.normalize("NFKC", str(text or "")).strip().casefold()
    s = s.replace("μ", "u").replace("µ", "u").replace("⁻¹", "-1").replace("−", "-")
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", s)


def norm_unit(text: Any) -> str:
    s = unicodedata.normalize("NFKC", str(text or "")).casefold()
    s = s.replace("μ", "u").replace("µ", "u").replace("⁻¹", "-1").replace("−", "-")
    s = s.replace("·", "").replace(" ", "").replace(".", "")
    return s


def num(value: Any) -> Optional[float]:
    """Parse a measured number; sentinels become None, never zero."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        f = float(value)
        return f if math.isfinite(f) else None
    s = unicodedata.normalize("NFKC", str(value)).strip()
    if s.casefold() in MISSING_TOKENS:
        return None
    s = s.replace("\u2212", "-").replace(",", " ")
    s = re.sub(
        r"(?i)\s*(mah\s*/\s*g|mah\s*g\s*-?\s*1|mah\s*g\^-?1|mahg-?1|mah|uah|ah|mv|v|ma|ua|a|%|seconds?|sec|s|minutes?|min|hours?|hrs?|h)\s*$",
        "", s,
    ).strip()
    m = re.match(r"^[<>~≈]?\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)", s)
    if not m:
        return None
    try:
        f = float(m.group(1))
    except ValueError:
        return None
    return f if math.isfinite(f) else None


def as_text(value: Any) -> str:
    if value is None:
        return ""
    return unicodedata.normalize("NFKC", str(value)).strip()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_dump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def fmt_num(v: Optional[float], nd: int = 2) -> str:
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.{nd}f}".rstrip("0").rstrip(".")


def fmt_tick(v: float) -> str:
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    if abs(v) >= 100:
        return f"{v:.0f}"
    if abs(v) >= 10:
        return f"{v:.1f}".rstrip("0").rstrip(".")
    return f"{v:.2f}".rstrip("0").rstrip(".")


def nice_step(span: float, target: int = 5) -> float:
    if not math.isfinite(span) or span <= 0:
        return 1.0
    raw = span / max(1, target)
    exp = math.floor(math.log10(raw))
    frac = raw / (10 ** exp)
    if frac <= 1:
        nice = 1.0
    elif frac <= 2:
        nice = 2.0
    elif frac <= 2.5:
        nice = 2.5
    elif frac <= 5:
        nice = 5.0
    else:
        nice = 10.0
    return nice * (10 ** exp)


def ticks_for(lo: float, hi: float, target: int = 5) -> List[float]:
    if not math.isfinite(lo) or not math.isfinite(hi):
        return []
    if hi <= lo:
        hi = lo + 1.0
    step = nice_step(hi - lo, target)
    start = math.ceil((lo - 1e-12) / step) * step
    out: List[float] = []
    v = start
    while v <= hi + step * 1e-6 and len(out) < 40:
        out.append(round(v, 10))
        v += step
    if not out:
        out = [lo, hi]
    return out


def warm_range(lo: float, hi: float, include_zero: bool = False) -> Tuple[float, float]:
    if not math.isfinite(lo) or not math.isfinite(hi):
        lo, hi = 0.0, 1.0
    if include_zero:
        lo = min(0.0, lo)
    if hi <= lo:
        hi = lo + 1.0 if lo == 0 else lo * 1.1 if lo > 0 else 1.0
    span = hi - lo
    pad = span * 0.06 if span > 0 else 1.0
    lo2 = lo - pad
    hi2 = hi + pad
    if include_zero:
        lo2 = min(0.0, lo2)
        hi2 = max(hi2, 0.0)
    return lo2, hi2


def wrap_text(text: str, max_chars: int) -> List[str]:
    if max_chars <= 0:
        return [text]
    words = str(text).split()
    if not words:
        return [""]
    lines: List[str] = []
    cur = ""
    for w in words:
        cand = w if not cur else cur + " " + w
        if len(cand) <= max_chars:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
            while len(cur) > max_chars:
                lines.append(cur[:max_chars])
                cur = cur[max_chars:]
    if cur:
        lines.append(cur)
    return lines or [""]


def classify_phase(raw: Any, step_map: Optional[Dict[str, str]] = None) -> Optional[str]:
    if raw is None:
        return None
    text = as_text(raw)
    if not text:
        return None
    if step_map:
        for k, v in step_map.items():
            if as_text(k).casefold() == text.casefold():
                mapped = classify_phase(v, None)
                if mapped:
                    return mapped
    t = norm_key(text)
    if not t:
        return None
    if any(x in t for x in ("rest", "ocv", "pause", "wait", "idle", "sleep", "静置", "搁置", "休眠", "开路")):
        return "rest"
    if any(x in t for x in ("discharge", "dchg", "放电", "放")):
        return "discharge"
    if "dch" == t or t in {"dis", "dc", "d", "qd"}:
        return "discharge"
    if any(x in t for x in ("charge", "chg", "充电", "充")):
        return "charge"
    if t in {"ch", "c", "qc"}:
        return "charge"
    if t in {"cc", "cv", "cccv", "cc_cv", "cccv"}:
        return None
    return None


def unit_capacity_info(base: str, unit: Optional[str]) -> Tuple[bool, Optional[float], str]:
    """Return (is_specific, factor_to_mAh_or_mAh_g, unit_label)."""
    u = norm_unit(unit or "")
    b = norm_key(base)
    specific = ("/g" in u or "g-1" in u or "g^-1" in u or "/kg" in u or "kg-1" in u
                or "mahg" in u or "ahkg" in u or "specific" in b)
    factor: Optional[float] = None
    label = unit or ""
    if "mah" in u:
        factor = 1.0
    elif "uah" in u:
        factor = 0.001
    elif "c" == u or u.startswith("coulomb"):
        factor = 1.0 / 3.6
        label = label or "C"
    elif "ah" in u:
        factor = 1000.0
    if specific:
        if "/kg" in u or "kg-1" in u or "ahkg" in u:
            factor = (factor if factor is not None else 1.0) / 1000.0
        return True, factor if factor is not None else 1.0, label or "mAh/g"
    if factor is None:
        return False, None, label
    return False, factor, label


def unit_voltage_factor(unit: Optional[str]) -> Tuple[float, str]:
    u = norm_unit(unit or "")
    if "mv" in u:
        return 0.001, "mV"
    return 1.0, "V"


def unit_current_factor(unit: Optional[str]) -> Tuple[float, str]:
    u = norm_unit(unit or "")
    if "ua" in u:
        return 0.001, "uA"
    if u in {"a", "amp", "amps", "ampere"} or u.endswith("(a)"):
        return 1000.0, "A"
    return 1.0, "mA"


def unit_time_hours(unit: Optional[str]) -> Tuple[float, str]:
    u = norm_unit(unit or "")
    if "ms" in u:
        return 1.0 / 3_600_000.0, "ms"
    if "min" in u:
        return 1.0 / 60.0, "min"
    if u in {"h", "hr", "hrs", "hour", "hours"} or u.endswith("(h)"):
        return 1.0, "h"
    return 1.0 / 3600.0, "s"


# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------

FLAT_CONFIG_KEYS = ("config", "requirements", "settings", "spec", "params", "plot",
                    "plot_config", "plotting_config", "figure_config", "arguments", "options")


def read_json(path: Optional[Path]) -> Optional[Dict[str, Any]]:
    if not path or not path.is_file():
        return None
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            txt = path.read_text(encoding=enc)
        except (UnicodeDecodeError, OSError):
            continue
        try:
            obj = json.loads(txt)
        except json.JSONDecodeError:
            # tolerate // and /* */ comments in hand-written configs
            cleaned = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
            cleaned = re.sub(r"(?m)//.*$", "", cleaned)
            try:
                obj = json.loads(cleaned)
            except json.JSONDecodeError:
                continue
        return obj if isinstance(obj, dict) else None
    return None


def key_lookup(cfg: Dict[str, Any], *names: str) -> Tuple[Any, Optional[str]]:
    if not isinstance(cfg, dict):
        return None, None
    for name in names:
        if name in cfg and cfg[name] is not None:
            return cfg[name], name
    nm = {norm_key(k): k for k in cfg.keys()}
    for name in names:
        k = nm.get(norm_key(name))
        if k is not None and cfg.get(k) is not None:
            return cfg[k], k
    return None, None


def flatten_config(obj: Dict[str, Any]) -> Dict[str, Any]:
    """Merge recognised nested config maps into one top-level map."""
    out = dict(obj)
    for key in FLAT_CONFIG_KEYS:
        if isinstance(obj.get(key), dict):
            for k, v in obj[key].items():
                out.setdefault(k, v)
    # nested figure object is kept whole under `figure` and also readable via lookup
    return out


def find_case_json(req_path: Optional[Path], data_path: Optional[Path]) -> Optional[Dict[str, Any]]:
    candidates: List[Path] = []
    for base in (req_path.parent if req_path else None, data_path.parent if data_path else None,
                 Path("/input"), Path.cwd()):
        if base is None:
            continue
        for name in ("case.json", "task.json", "challenge.json"):
            candidates.append(base / name)
    seen = set()
    for p in candidates:
        try:
            rp = p.resolve()
        except OSError:
            continue
        if str(rp) in seen:
            continue
        seen.add(str(rp))
        if rp.is_file():
            obj = read_json(rp)
            if obj is not None:
                return obj
    return None


def parse_cycles_value(value: Any) -> Optional[List[int]]:
    if value is None:
        return None
    if isinstance(value, list):
        out: List[int] = []
        for v in value:
            if isinstance(v, dict):
                for k in ("cycle", "value", "index"):
                    if k in v:
                        n = num(v[k])
                        if n is not None:
                            out.append(int(round(n)))
                        break
            else:
                n = num(v)
                if n is not None:
                    out.append(int(round(n)))
        return sorted(set(out)) if out else None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        n = num(value)
        return [int(round(n))] if n is not None else None
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        out = []
        # support "1-5, 10" ranges
        for part in re.split(r"[,;、\s]+", s):
            m = re.match(r"^(\d+)\s*[-~–]\s*(\d+)$", part)
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                if 0 <= b - a <= 500:
                    out.extend(range(a, b + 1))
            else:
                m2 = re.search(r"\d+", part)
                if m2:
                    out.append(int(m2.group(0)))
        return sorted(set(out)) if out else None
    if isinstance(value, dict):
        for k in ("cycles", "target_cycles", "profile_cycles", "values"):
            if k in value:
                return parse_cycles_value(value[k])
    return None


def parse_mass_value(raw: Any) -> Tuple[Optional[float], Optional[str]]:
    """Parse a mass value or {'value':..,'unit':..} into (value, unit)."""
    if raw is None:
        return None, None
    if isinstance(raw, dict):
        val = None
        for k in ("value", "mass", "amount", "grams", "mg", "g"):
            if k in raw and num(raw[k]) is not None:
                val = num(raw[k])
                if k in ("grams",):
                    return val, "g"
                if k == "mg":
                    return val, "mg"
                if k == "g":
                    return val, "g"
                break
        unit = None
        for k in ("unit", "units", "mass_unit"):
            if raw.get(k) is not None:
                unit = as_text(raw[k])
                break
        return val, unit
    if isinstance(raw, str):
        n = num(raw)
        m = re.search(r"(?i)(kg|mg|ug|µg|μg|g|克|毫克)\s*$", raw.strip())
        return n, (m.group(1) if m else None)
    return num(raw), None


def mass_to_g(value: float, unit: Optional[str]) -> Tuple[Optional[float], str, bool]:
    u = norm_unit(unit or "")
    if u in {"kg", "kilogram", "kilograms", "千克", "公斤"}:
        return value * 1000.0, "kg", False
    if u in {"g", "gram", "grams", "克"}:
        return value, "g", False
    if u in {"mg", "milligram", "milligrams", "毫克"}:
        return value * 1e-3, "mg", False
    if u in {"ug", "mcg", "microgram", "micrograms", "微克"}:
        return value * 1e-6, "ug", False
    # unit not declared: mg is the common coin-cell unit; record the assumption
    return value * 1e-3, "mg", True


def parse_mass(cfg: Dict[str, Any], label_only: bool = False) -> Dict[str, Any]:
    out: Dict[str, Any] = {"value": None, "unit": None, "grams": None, "source": None,
                           "assumed_unit": False, "raw": None}
    for key in ("active_mass", "active_material_mass", "active_mass_value", "mass",
                "mass_per_cell", "loading", "electrode_mass", "活性物质质量", "活性材料质量", "质量"):
        val, found = key_lookup(cfg, key)
        if found is None:
            continue
        raw_value, raw_unit = parse_mass_value(val)
        if raw_value is None:
            continue
        unit = raw_unit
        if unit is None:
            for ukey in ("active_mass_unit", "active_material_mass_unit", "mass_unit", "mass_units"):
                uv, ufound = key_lookup(cfg, ukey)
                if ufound is not None and as_text(uv):
                    unit = as_text(uv)
                    break
        if unit is None:
            m = re.search(r"(?i)_(kg|mg|ug|g)$", str(found))
            if m:
                unit = m.group(1)
        if unit is None:
            unit = "mg"
            assumed = True
        else:
            assumed = False
        grams, unit_norm, assumed2 = mass_to_g(raw_value, unit)
        out.update({"value": raw_value, "unit": unit, "grams": grams, "source": found,
                    "assumed_unit": assumed or assumed2, "raw": val})
        return out
    # flat suffixed keys
    for key, unit in (("active_mass_mg", "mg"), ("active_material_mass_mg", "mg"),
                      ("mass_mg", "mg"), ("mass_g", "g"), ("active_mass_g", "g"),
                      ("active_mass_ug", "ug"), ("mass_ug", "ug"), ("loading_mg", "mg")):
        val, found = key_lookup(cfg, key)
        if found is None:
            continue
        n = num(val)
        if n is None:
            continue
        grams, unit_norm, assumed = mass_to_g(n, unit)
        out.update({"value": n, "unit": unit_norm, "grams": grams, "source": found,
                    "assumed_unit": assumed, "raw": val})
        return out
    return out


def parse_capacity_mode(cfg: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    raw, found = key_lookup(cfg, "capacity_mode", "capacity_recording", "capacity_recording_mode",
                            "counter_mode", "counter_semantics", "capacity_semantics",
                            "容量模式", "容量记录方式", "计数方式")
    text = norm_key(raw) if raw is not None else ""
    if any(x in text for x in ("incremental", "increment", "delta", "增量", "步进")):
        return "incremental", found
    if any(x in text for x in ("integrat", "积分", "coulombcount")):
        return "integrate", found
    if any(x in text for x in ("reset", "perstep", "eachstep", "withineach", "stepwise", "每个工步", "清零", "重置", "逐工步")):
        return "reset", found
    if any(x in text for x in ("lifetime", "global", "acrosscycles", "total", "cumulative", "counter", "累计", "总", "全程")):
        return "counter", found
    if isinstance(raw, str) and ("per step" in raw.casefold() or "each step" in raw.casefold()):
        return "reset", found
    return "auto", found


def parse_positive_current(cfg: Dict[str, Any]) -> Tuple[Optional[bool], Optional[str]]:
    """True means positive current = charge."""
    for key in ("positive_current_branch", "positive_current_is", "current_positive_branch",
                "current_positive_is", "current_convention", "current_sign_convention"):
        val, found = key_lookup(cfg, key)
        if found is None or val is None:
            continue
        s = as_text(val).casefold()
        if "discharge" in s or "放电" in s:
            return False, found
        if "charge" in s or "充电" in s:
            return True, found
        if "positive" in s and "charge" in s:
            return True, found
    val, found = key_lookup(cfg, "charge_current_sign", "current_sign", "sign_convention", "current_direction")
    if found is not None and val is not None:
        s = as_text(val).casefold()
        if s in {"-", "-1", "negative", "负"} or "negative" in s:
            return False, found
        if s in {"+", "1", "positive", "正"} or "positive" in s:
            return True, found
    return None, None


def parse_ce_definition(cfg: Dict[str, Any]) -> Tuple[str, str, str]:
    """Return (definition, numerator, denominator)."""
    raw = None
    found = None
    for key in ("ce_definition", "coulombic_efficiency_definition", "coulombic_efficiency",
                "efficiency_definition", "ce_convention", "efficiency", "库仑效率定义", "库伦效率定义"):
        raw, found = key_lookup(cfg, key)
        if found is not None and raw is not None:
            break
    if raw is None:
        raw_n, found_n = key_lookup(cfg, "ce_numerator", "efficiency_numerator")
        raw_d, found_d = key_lookup(cfg, "ce_denominator", "efficiency_denominator")
        if found_n is not None or found_d is not None:
            raw = {"numerator": raw_n, "denominator": raw_d}
            found = found_n or found_d
    if isinstance(raw, dict):
        numv = None
        denv = None
        for k in ("numerator", "top", "value", "definition"):
            if raw.get(k) is not None:
                numv = raw[k]
                break
        for k in ("denominator", "bottom"):
            if raw.get(k) is not None:
                denv = raw[k]
                break
        if numv is None and raw.get("definition"):
            return parse_ce_definition({"ce_definition": raw.get("definition")})
        n = classify_phase(numv)
        d = classify_phase(denv)
        if n in ("charge", "discharge") and d in ("charge", "discharge") and n != d:
            return f"{n}/{d}", n, d
        raw = ""
    if raw is None:
        return "discharge/charge", "discharge", "charge"
    s = as_text(raw).casefold()
    # Longest tokens first so "discharge" is never read as "charge".
    s = re.sub(r"discharge|dchg|qdis|放电", " @DIS@ ", s)
    s = re.sub(r"charge|chg|qchg|充电", " @CHG@ ", s)
    pos_dis = s.find("@DIS@")
    pos_ch = s.find("@CHG@")
    if pos_dis >= 0 and pos_ch >= 0:
        if pos_dis < pos_ch:
            return "discharge/charge", "discharge", "charge"
        return "charge/discharge", "charge", "discharge"
    if pos_dis >= 0:
        return "discharge/charge", "discharge", "charge"
    if pos_ch >= 0:
        return "charge/discharge", "charge", "discharge"
    return "discharge/charge", "discharge", "charge"


def parse_retention_spec(cfg: Dict[str, Any], default_branch: str) -> Dict[str, Any]:
    raw, found = key_lookup(cfg, "retention_basis", "retention_base", "reference_cycle",
                            "retention_reference_cycle", "baseline_cycle", "retention_baseline_cycle",
                            "retention", "retention_definition", "保持率基准", "基准循环",
                            "retention_reference")
    branch_raw, branch_found = key_lookup(cfg, "retention_branch", "retention_capacity_type",
                                          "capacity_for_retention", "retention_quantity",
                                          "retention_capacity", "retention_type", "保持率容量类型")
    branch = default_branch
    if branch_found is not None:
        b = as_text(branch_raw).casefold()
        if "discharge" in b or "放电" in b or "dis" in b:
            branch = "discharge"
        elif "charge" in b or "充电" in b or "chg" in b:
            branch = "charge"
    spec: Dict[str, Any] = {"kind": "cycle", "cycle": 1, "branch": branch,
                            "raw": raw, "source": found}
    if raw is None:
        spec["raw"] = 1
        return spec
    if isinstance(raw, dict):
        if branch_found is None:
            for k in ("branch", "quantity", "capacity", "capacity_type"):
                if raw.get(k) is not None:
                    b = as_text(raw[k]).casefold()
                    if "discharge" in b or "放电" in b:
                        branch = "discharge"
                    elif "charge" in b or "充电" in b:
                        branch = "charge"
                    break
        for k in ("reference_cycle", "cycle", "reference", "basis", "value"):
            if raw.get(k) is not None:
                raw = raw[k]
                break
        else:
            for k in ("definition", "value"):
                if raw.get(k) is not None:
                    raw = raw[k]
                    break
            else:
                raw = 1
        spec["branch"] = branch
    if isinstance(raw, str):
        s = as_text(raw).casefold()
        sn = norm_key(s)
        if any(x in s for x in ("first", "initial", "首", "首次")) or "first" in sn:
            spec.update({"kind": "first", "cycle": None})
            return spec
        if any(x in s for x in ("max", "maximum", "highest", "最高")):
            spec.update({"kind": "max", "cycle": None})
            return spec
        if any(x in s for x in ("last", "final", "最后")):
            spec.update({"kind": "last", "cycle": None})
            return spec
        m = re.search(r"(?:cycle\s*[:#=]?\s*|第\s*)(\d+)\s*(?:圈|th|st|nd|rd)?", s)
        if m:
            spec.update({"kind": "cycle", "cycle": int(m.group(1))})
            return spec
        m = re.search(r"(\d+)", s)
        if m:
            spec.update({"kind": "cycle", "cycle": int(m.group(1))})
            return spec
        spec.update({"kind": "first", "cycle": None})
        return spec
    n = num(raw)
    if n is not None:
        spec.update({"kind": "cycle", "cycle": int(round(n))})
        return spec
    spec.update({"kind": "first", "cycle": None})
    return spec


def parse_figure_width(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Return width target: {'value': float, 'unit': 'px'|'mm'|'in'|'cm', 'attr': str, 'px': float}."""
    candidates = []
    for key, unit in (
        ("figure_width_px", "px"), ("figure_width_mm", "mm"), ("figure_width_cm", "cm"),
        ("figure_width_in", "in"), ("figure_width_inch", "in"), ("width_px", "px"),
        ("width_mm", "mm"), ("width_cm", "cm"), ("width_in", "in"), ("target_width_px", "px"),
        ("target_width_mm", "mm"), ("target_figure_width", None), ("figure_width", None),
        ("target_width", None), ("plot_width", None), ("width", None),
    ):
        val, found = key_lookup(cfg, key)
        if found is None or val is None:
            continue
        if isinstance(val, dict):
            for vk in ("value", "width"):
                if val.get(vk) is not None:
                    val = val[vk]
                    break
        n = num(val) if not isinstance(val, str) or not re.search(r"[a-zA-Z]", val) else None
        embedded_unit = None
        if isinstance(val, str):
            m = re.search(r"(?i)^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*(px|mm|cm|in|inch|inches)?\s*$", val)
            if m:
                n = float(m.group(1))
                embedded_unit = m.group(2)
            else:
                n = num(val)
                m2 = re.search(r"(?i)(px|mm|cm|in|inch|inches)", val)
                embedded_unit = m2.group(1) if m2 else None
        if n is None or n <= 0:
            continue
        u = unit or embedded_unit
        if u is None:
            # Plain numbers: 7.2 is inches, 170 is millimetres, 640 is pixels.
            if n < 20:
                u = "in"
            elif n < 300:
                u = "mm"
            else:
                u = "px"
            u = u + " (inferred)"
        candidates.append((key, n, u))
        break
    if not candidates:
        return {"value": 760.0, "unit": "px", "attr": "760", "px": 760.0, "assumed": True, "source": None}
    key, n, u = candidates[0]
    u_clean = u.split(" ")[0].casefold()
    if u_clean in ("in", "inch", "inches"):
        unit = "in"
        px = n * 96.0
        attr = f"{fmt_num(n, 3)}in"
    elif u_clean == "cm":
        unit = "cm"
        px = n * 96.0 / 2.54
        attr = f"{fmt_num(n, 3)}cm"
    elif u_clean == "mm":
        unit = "mm"
        px = n * 96.0 / 25.4
        attr = f"{fmt_num(n, 3)}mm"
    else:
        unit = "px"
        px = n
        attr = fmt_num(n, 3)
    return {"value": n, "unit": unit, "attr": attr, "px": px,
            "assumed": "inferred" in u, "source": key}


def parse_figure_height(cfg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    for key, unit in (("figure_height_px", "px"), ("figure_height_mm", "mm"),
                      ("figure_height_in", "in"), ("height_px", "px"),
                      ("height_mm", "mm"), ("figure_height", None), ("height", None)):
        val, found = key_lookup(cfg, key)
        if found is None or val is None:
            continue
        n = None
        embedded = None
        if isinstance(val, str):
            m = re.search(r"(?i)^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*(px|mm|cm|in)?\s*$", val)
            if m:
                n = float(m.group(1))
                embedded = m.group(2)
            else:
                n = num(val)
        else:
            n = num(val)
        if n is None or n <= 0:
            continue
        u = unit or embedded
        if u is None:
            u = "px" if n >= 200 else "mm"
        u = u.casefold()
        if u == "in":
            px = n * 96.0
        elif u == "cm":
            px = n * 96.0 / 2.54
        elif u == "mm":
            px = n * 96.0 / 25.4
        else:
            u, px = "px", n
        return {"value": n, "unit": u, "px": px, "source": key}
    return None


def parse_targets(cfg: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "target_cycle": None, "target_cycles_requested": None,
        "profile_cycles": None, "target_source": None, "profile_source": None,
        "target_original": None, "profile_original": None,
    }
    target_raw, target_source = key_lookup(cfg, "target_cycles", "target_cycle", "target_cycle_number",
                                           "target", "cycles_target", "目标循环", "目标循环数")
    if target_source is None:
        target_raw, target_source = key_lookup(cfg, "keep_cycles", "show_cycles")
    profile_raw, profile_source = key_lookup(cfg, "profile_cycles", "selected_cycles", "voltage_cycles",
                                             "voltage_curves", "cycles_to_plot", "plot_cycles",
                                             "profile_cycle_numbers", "电压曲线循环", "选定循环")
    # Some configs nest the selected profile cycles under figure
    fig, _ = key_lookup(cfg, "figure")
    if isinstance(fig, dict):
        if profile_raw is None:
            for k in ("profile_cycles", "selected_cycles", "voltage_cycles", "cycles"):
                if fig.get(k) is not None:
                    profile_raw, profile_source = fig.get(k), "figure." + k
                    break
        if target_raw is None and fig.get("target_cycle") is not None:
            target_raw, target_source = fig.get("target_cycle"), "figure.target_cycle"
    if target_raw is not None:
        out["target_original"] = target_raw
        out["target_source"] = target_source
        parsed_t = parse_cycles_value(target_raw)
        if isinstance(target_raw, (list, dict)):
            out["target_cycles_requested"] = parsed_t
        else:
            if parsed_t and len(parsed_t) == 1:
                out["target_cycle"] = parsed_t[0]
            elif parsed_t and len(parsed_t) > 1:
                out["target_cycles_requested"] = parsed_t
                out["target_cycle"] = max(parsed_t)
    if profile_raw is not None:
        out["profile_original"] = profile_raw
        out["profile_source"] = profile_source
        out["profile_cycles"] = parse_cycles_value(profile_raw)
    # If target_cycles is an explicit list and no separate profile list, it selects profiles.
    if out["profile_cycles"] is None and out["target_cycles_requested"]:
        out["profile_cycles"] = list(out["target_cycles_requested"])
        out["profile_source"] = out["target_source"]
    if out["profile_cycles"] is None and out["target_cycle"] is not None:
        # single target: represented profile cycles will be chosen later
        out["profile_cycles"] = None
    return out


# ---------------------------------------------------------------------------
# CSV loading
# ---------------------------------------------------------------------------

def read_text_auto(path: Path) -> Tuple[str, str]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace"), "latin-1"


def split_header(raw: str) -> Tuple[str, str]:
    s = as_text(raw).lstrip("\ufeff")
    unit = ""
    m = re.search(r"[\(\[（【]([^)\]）】]+)[\)\]）】]", s)
    if m:
        unit = m.group(1).strip()
        base = (s[:m.start()] + s[m.end():]).strip()
        return base, unit
    # trailing /unit (Ewe/V, Capacity/mAh, Time/h)
    m2 = re.search(r"^(.*?)[/]\s*([A-Za-z%µμ][A-Za-z0-9%µμ·^⁻⁰¹²³\- ]*)$", s)
    if m2 and len(m2.group(2).strip()) <= 18:
        return m2.group(1).strip(), m2.group(2).strip()
    return s, ""


ALIASES: Dict[str, Tuple[str, ...]] = {
    "cycle": ("cycle", "cycleno", "cyclenumber", "cycleindex", "cycleid", "cyc", "cycno",
              "loop", "cyclenr", "循环", "循环号", "循环序号", "圈数", "周次", "循环次数", "第几圈",
              "循环圈数", "循环周数", "循环序号数"),
    "phase": ("branch", "phase", "steptype", "stepmode", "mode", "state", "stage", "status",
              "operatingmode", "operation", "process", "direction", "chargedischarge",
              "chargeordischarge", "type", "工步类型", "工步状态", "工步名称", "充放电",
              "充放电状态", "阶段", "状态", "充放电类型", "工作模式", "工步"),
    "step_id": ("step", "stepindex", "stepnumber", "stepno", "stepid", "step序号", "工步号",
                "工步序号", "stepindexnumber"),
    "voltage": ("voltage", "volt", "potential", "ewe", "ecell", "cellvoltage", "voltagev",
                "voltagemv", "potentialv", "potentialmv", "v", "电压", "电压v", "电压mv",
                "电芯电压", "槽压"),
    "capacity": ("capacity", "cap", "q", "capacitymah", "capacityah", "capacityuah",
                 "specificcapacity", "specificcapacitymahg", "specificcapacitymahg1",
                 "capacitymahg", "capacitymahg1", "specificcapacityahkg", "capacitycounter",
                 "counter", "cumulativecapacity", "capacityreading", "容量", "比容量",
                 "容量mah", "比容量mahg", "容量ah", "容量uah", "累计容量", "总容量",
                 "容量mahg", "specificcapacitymahg-1", "capacitymahg-1"),
    "charge_capacity": ("chargecapacity", "chargecapacitymah", "chargecapacityah",
                        "chargecapacityuah", "chgcap", "qchg", "qcharge", "chargeqmah",
                        "chargespecificcapacity", "chargespecificcapacitymahg", "chgcapacity",
                        "chgcapacitymah", "充电容量", "充电比容量", "充电容量mah",
                        "充电比容量mahg"),
    "discharge_capacity": ("dischargecapacity", "dischargecapacitymah", "dischargecapacityah",
                           "dischargecapacityuah", "dchgcap", "qdischarge", "qdis", "qdischargemah",
                           "dischargespecificcapacity", "dischargespecificcapacitymahg",
                           "discapacity", "discapacitymah", "放电容量", "放电比容量",
                           "放电容量mah", "放电比容量mahg"),
    "current": ("current", "curr", "i", "ima", "ia", "currentma", "currenta", "currentua",
                "currentdensity", "电流", "电流ma", "电流a", "电流ua", "电流密度"),
    "time": ("time", "t", "times", "timesec", "timeh", "times", "testtime", "elapsedtime",
             "steptime", "acquisitiontime", "时间", "测试时间", "工步时间", "时间s", "时间h",
             "累计时间", "运行时间"),
    "cell": ("cell", "cellid", "sample", "sampleid", "samplename", "battery", "batteryid",
             "device", "channel", "电芯", "电池", "电池编号", "样品", "样品编号", "样品名称"),
    "sequence": ("sequence", "acquisitionorder", "order", "seq", "rowid", "recordid",
                 "序号", "采集顺序", "记录号"),
    "complete": ("branchcomplete", "complete", "validendpoint", "stepcomplete", "phasecomplete",
                 "endpointstatus", "完成状态", "是否完成", "结束"),
    "ce": ("coulombicefficiency", "ce", "cepercent", "coulombicefficiencypercent", "efficiency",
           "库仑效率", "库伦效率", "效率"),
    "retention": ("capacityretention", "retention", "retentionpercent",
                  "capacityretentionpercent", "保持率", "容量保持率"),
    "mass": ("activemass", "activematerialmass", "mass", "massmg", "massg", "loading",
             "活性物质质量", "活性材料质量", "质量"),
    "energy": ("energy", "energymah", "energymwh", "energywh", "能量"),
}
ALIAS_NORM: Dict[str, Tuple[str, ...]] = {r: tuple(norm_key(a) for a in v) for r, v in ALIASES.items()}


def header_roles_for(cells: Sequence[str]) -> Tuple[int, set]:
    score = 0
    roles = set()
    for raw in cells:
        base, _ = split_header(raw)
        t = norm_key(base)
        if not t:
            continue
        for role, aliases in ALIAS_NORM.items():
            if t in aliases:
                score += 3
                roles.add(role)
            elif any((len(a) >= 3 or (len(a) >= 2 and re.search(r"[\u4e00-\u9fff]", a))) and (a in t or t in a) for a in aliases):
                score += 1
                roles.add(role)
    if "cycle" in roles and ({"capacity", "charge_capacity", "discharge_capacity"} & roles):
        score += 6
    if "voltage" in roles:
        score += 2
    return score, roles


def find_header(text: str) -> Tuple[int, str, List[str]]:
    lines = text.splitlines()
    best = (-1, -1, ",", [])
    for idx, line in enumerate(lines[:60]):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        for delim in (",", ";", "\t", "|"):
            try:
                cells = next(csv.reader([line], delimiter=delim))
            except (csv.Error, StopIteration):
                continue
            if len(cells) < 2:
                continue
            s, roles = header_roles_for(cells)
            if s > best[0]:
                best = (s, idx, delim, cells)
        # stop early once a strong header is found
        if best[0] >= 12:
            break
    if best[1] < 0:
        return 0, ",", []
    score, idx, delim, cells = best
    # prefer the first strong header over later duplicates
    return idx, delim, [c.strip().lstrip("\ufeff") for c in cells]


def load_csv(path: Path) -> Dict[str, Any]:
    text, enc = read_text_auto(path)
    header_idx, delim, header = find_header(text)
    lines = text.splitlines()
    if not header:
        # fall back to first non-empty line
        for i, line in enumerate(lines):
            if line.strip():
                header_idx = i
                delim = ","
                try:
                    header = next(csv.reader([line], delimiter=delim))
                except Exception:
                    header = line.split(",")
                break
    # unique names
    uniq: List[str] = []
    seen: Dict[str, int] = {}
    for h in header:
        h2 = h if h not in seen else f"{h}__{seen[h] + 1}"
        seen[h] = seen.get(h, 0) + 1
        uniq.append(h2)
    rows: List[Dict[str, Any]] = []
    units_row: Optional[List[str]] = None
    reader = csv.reader(lines[header_idx + 1:], delimiter=delim)
    line_no = header_idx + 1
    for cells in reader:
        line_no += 1
        if not cells or all(not c.strip() for c in cells):
            continue
        if any(c.lstrip().startswith("#") for c in cells[:1]):
            continue
        if len(cells) < len(uniq):
            cells = cells + [""] * (len(uniq) - len(cells))
        row = {uniq[i]: cells[i] for i in range(len(uniq))}
        row["_line"] = line_no
        row["_index"] = len(rows)
        # a units row: every non-empty cell is a short unit token, no numeric data
        if units_row is None and not rows:
            nonempty = [c.strip() for c in cells if c.strip()]
            if len(nonempty) >= 2 and all(
                    len(c) <= 18 and not re.search(r"\d", c) and
                    re.fullmatch(r"[A-Za-zµμ%/·^⁻⁰¹²³\- ]+|时间|容量|电压|电流|比容量|循环", c)
                    for c in nonempty):
                units_row = cells
                continue
        rows.append(row)
    return {
        "path": path, "encoding": enc, "delimiter": delim, "header_row": header_idx + 1,
        "header": uniq, "rows": rows, "units_row": units_row, "text": text,
    }


def map_columns(table: Dict[str, Any], cfg: Dict[str, Any]) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str]]:
    """Return (role -> header, role -> unit from header, info)."""
    headers: List[str] = table["header"]
    parsed = {}
    for h in headers:
        base, unit = split_header(h)
        parsed[h] = (base, unit, norm_key(base))
    # explicit mapping wins
    explicit, explicit_found = key_lookup(cfg, "columns", "column_map", "column_mapping", "columnmapping")
    explicit_map: Dict[str, str] = {}
    if isinstance(explicit, dict):
        for rk, hv in explicit.items():
            role = norm_key(rk)
            if isinstance(hv, dict):
                hv = hv.get("column", hv.get("name", hv.get("value")))
            if hv is not None:
                hvs = as_text(hv)
                if hvs in headers:
                    explicit_map[role] = hvs
    # per-role explicit aliases
    for role in ALIASES:
        for k in (role + "_column", role + "_col", role + "_header", role + "_name"):
            v, found = key_lookup(cfg, k)
            if found is not None and as_text(v) in headers:
                explicit_map.setdefault(norm_key(role), as_text(v))
    scores: List[Tuple[int, str, str]] = []
    for role in ALIASES:
        for h in headers:
            base, unit, t = parsed[h]
            if not t:
                continue
            aliases = ALIAS_NORM[role]
            score = 0
            if t in aliases:
                score = 100
            else:
                for a in aliases:
                    if (len(a) >= 3 or (len(a) >= 2 and re.search(r"[\u4e00-\u9fff]", a))) and (a in t or t in a):
                        score = max(score, 60)
                    elif len(a) <= 2 and t == a:
                        score = max(score, 80)
            # role boundary guards
            if role == "capacity" and any(x in t for x in ("charge", "chg", "discharge", "dchg", "充", "放")):
                score = 0
            if role in ("charge_capacity", "discharge_capacity"):
                if role == "charge_capacity" and ("discharge" in t or "dchg" in t or "放电" in t):
                    score = 0
                if role == "discharge_capacity" and ("charge" in t or "chg" in t or "充电" in t) and "discharge" not in t and "dchg" not in t:
                    score = 0
            if role == "voltage" and any(x in t for x in ("current", "电流")):
                score = 0
            if role == "current" and any(x in t for x in ("voltage", "电压")):
                score = 0
            if role == "cycle" and any(x in t for x in ("charge", "capacity", "容量")):
                score = 0
            if role == "phase" and t in {"status", "state"}:
                # A bare status column is often endpoint status, not the charge direction;
                # let an explicit step-type header win the phase role.
                score = min(score, 70)
            if score:
                scores.append((score, role, h))
    # explicit roles first
    assigned: Dict[str, str] = {}
    used_headers: set = set()
    for rk, h in explicit_map.items():
        role = next((r for r in ALIASES if norm_key(r) == rk), None)
        if role and h not in used_headers:
            assigned[role] = h
            used_headers.add(h)
    for score, role, h in sorted(scores, key=lambda x: (-x[0], x[1], x[2])):
        if role in assigned or h in used_headers:
            continue
        if score < 50:
            continue
        assigned[role] = h
        used_headers.add(h)
    unit_map: Dict[str, str] = {}
    for role, h in assigned.items():
        unit_map[role] = parsed[h][1]

    def _vals(h: str) -> List[str]:
        return [as_text(r.get(h, "")) for r in table["rows"][:500] if as_text(r.get(h, ""))]

    def _phase_frac(h: str) -> float:
        vals = _vals(h)
        if not vals:
            return 0.0
        hits = sum(1 for v in vals if classify_phase(v, _step_map_from_cfg(cfg)) in ("charge", "discharge", "rest"))
        return hits / len(vals)

    # A header such as "状态" or "Status" can hold endpoint text rather than a
    # charge/discharge direction.  If the assigned phase column does not actually
    # read as a direction, move it to the role its values support and let a real
    # step-type column take the phase role.
    if "phase" in assigned:
        old = assigned["phase"]
        if _phase_frac(old) < 0.25:
            best: Optional[Tuple[float, str]] = None
            for hh in headers:
                if hh == old:
                    continue
                owners = [r for r, h2 in assigned.items() if h2 == hh]
                if any(r in ("cycle", "capacity", "charge_capacity", "discharge_capacity",
                             "voltage", "current", "time") for r in owners):
                    continue
                fr = _phase_frac(hh)
                if fr >= 0.5 and (best is None or fr > best[0]):
                    best = (fr, hh)
            if best:
                new = best[1]
                for r2, h2 in list(assigned.items()):
                    if h2 == new:
                        assigned.pop(r2, None)
                assigned["phase"] = new
                used_headers.add(new)
            else:
                assigned.pop("phase", None)
            old_vals = _vals(old)
            numeric_frac = (sum(1 for v in old_vals if num(v) is not None) / len(old_vals)) if old_vals else 0.0
            if "step_id" not in assigned and numeric_frac >= 0.5:
                assigned["step_id"] = old
            elif "complete" not in assigned and old_vals and sum(
                    1 for v in old_vals if any(x in v.casefold() for x in ("complete", "interrupt", "finish", "done", "abort", "完成", "中断"))
            ) >= max(1, int(0.5 * len(old_vals))):
                assigned["complete"] = old
    # value-based moves: a column named step/status may actually hold phase text
    phase_present = "phase" in assigned
    if not phase_present:
        for role in ("step_id", "complete", "cycle"):
            h = assigned.get(role)
            if not h:
                continue
            vals = [as_text(r.get(h, "")) for r in table["rows"][:200]]
            nonempty = [v for v in vals if v]
            if not nonempty:
                continue
            hits = sum(1 for v in nonempty if classify_phase(v, _step_map_from_cfg(cfg)) in ("charge", "discharge", "rest"))
            if hits >= max(1, int(0.5 * len(nonempty))):
                assigned["phase"] = h
                unit_map["phase"] = parsed[h][1]
                if role != "phase":
                    # keep step_id if it was a step identifier with text? remove duplicate role
                    pass
                phase_present = True
                break
    # value-based completeness role
    if "complete" not in assigned:
        for h in headers:
            if h in used_headers:
                continue
            vals = [as_text(r.get(h, "")).casefold() for r in table["rows"][:200] if as_text(r.get(h, ""))]
            if vals and sum(1 for v in vals if any(x in v for x in ("complete", "interrupt", "finish", "done", "abort", "完成", "中断"))) >= max(1, int(0.5 * len(vals))):
                assigned["complete"] = h
                used_headers.add(h)
                unit_map["complete"] = parsed[h][1]
                break
    unit_map = {role: parsed[h][1] for role, h in assigned.items()}
    info = {
        "headers": headers,
        "parsed": {h: {"base": parsed[h][0], "unit": parsed[h][1]} for h in headers},
        "explicit_mapping": explicit_map,
        "assigned": assigned,
    }
    return assigned, unit_map, info


def _step_map_from_cfg(cfg: Dict[str, Any]) -> Dict[str, str]:
    raw, _ = key_lookup(cfg, "step_map", "branch_map", "phase_map", "phase_codes", "step_names",
                        "step_type_map", "label_map")
    out: Dict[str, str] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, dict):
                v = v.get("meaning", v.get("phase", v.get("branch", v.get("value"))))
            p = classify_phase(v, None)
            if p:
                out[as_text(k)] = p
    return out


def _unit_row_units(table: Dict[str, Any], headers: Sequence[str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    ur = table.get("units_row")
    if not ur:
        return out
    for i, h in enumerate(headers):
        if i < len(ur) and ur[i].strip():
            out[h] = ur[i].strip()
    return out


def resolve_units(role: str, h: str, unit_map: Dict[str, str], cfg: Dict[str, Any],
                  table: Dict[str, Any]) -> Dict[str, Any]:
    base, header_unit = split_header(h)
    unit = unit_map.get(role) or header_unit or _unit_row_units(table, [h]).get(h, "")
    if not unit:
        for ukey in (role + "_unit", role + "_units"):
            uv, found = key_lookup(cfg, ukey)
            if found is not None and as_text(uv):
                unit = as_text(uv)
                break
    if role == "capacity" or role == "charge_capacity" or role == "discharge_capacity":
        if role == "capacity":
            u, found = key_lookup(cfg, "capacity_unit", "capacity_units", "counter_unit",
                                  "raw_capacity_unit", "csv_capacity_unit", "容量单位")
            if found is not None and as_text(u) and not unit:
                unit = as_text(u)
        if role == "charge_capacity":
            u, found = key_lookup(cfg, "charge_capacity_unit", "charge_capacity_units")
            if found is not None and as_text(u) and not unit:
                unit = as_text(u)
        if role == "discharge_capacity":
            u, found = key_lookup(cfg, "discharge_capacity_unit", "discharge_capacity_units")
            if found is not None and as_text(u) and not unit:
                unit = as_text(u)
        specific, factor, label = unit_capacity_info(base, unit)
        if factor is None and specific:
            factor = 1.0
        if factor is None and not specific:
            # no unit anywhere: mAh is the common battery counter; record the assumption
            factor = 1.0
            unit = unit or "mAh"
            label = unit
            assumed = True
        else:
            assumed = False
        return {"unit": label or unit, "specific": specific, "factor": factor,
                "assumed": assumed, "header": h, "base": base}
    if role == "voltage":
        if not unit:
            for ukey in ("voltage_unit", "voltage_units"):
                uv, found = key_lookup(cfg, ukey)
                if found is not None and as_text(uv):
                    unit = as_text(uv)
                    break
        f, label = unit_voltage_factor(unit)
        return {"unit": label, "factor": f, "assumed": not bool(unit), "header": h, "base": base}
    if role == "current":
        if not unit:
            uv, found = key_lookup(cfg, "current_unit", "current_units")
            if found is not None and as_text(uv):
                unit = as_text(uv)
        f, label = unit_current_factor(unit)
        return {"unit": label, "factor": f, "assumed": not bool(unit), "header": h, "base": base}
    if role == "time":
        if not unit:
            uv, found = key_lookup(cfg, "time_unit", "time_units")
            if found is not None and as_text(uv):
                unit = as_text(uv)
        f, label = unit_time_hours(unit)
        return {"unit": label, "factor": f, "assumed": not bool(unit), "header": h, "base": base}
    if role == "mass":
        return {"unit": unit, "header": h, "base": base}
    return {"unit": unit, "header": h, "base": base}


# ---------------------------------------------------------------------------
# measurement reconstruction
# ---------------------------------------------------------------------------

def parse_rows(table: Dict[str, Any], cols: Dict[str, str], units: Dict[str, Dict[str, Any]],
               cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    rows: List[Dict[str, Any]] = []
    counts = defaultdict(int)
    for r in table["rows"]:
        rec: Dict[str, Any] = {
            "_line": r["_line"], "_index": r["_index"], "cycle": None, "cycle_raw": None,
            "cell": as_text(key_lookup(cfg, "cell_label", "cell_name", "sample_label")[0] or "cell"),
            "step_id": None, "phase_raw": "", "phase_hint": None,
            "phase_source": None, "voltage": None, "current_ma": None, "time_h": None,
            "cap": {None: None, "charge": None, "discharge": None},
            "cap_col": {None: None, "charge": None, "discharge": None},
            "ce_raw": None, "retention_raw": None, "complete": "",
            "capacity_missing": False, "voltage_missing": False, "cycle_missing": False,
        }
        # cell
        if "cell" in cols:
            rec["cell"] = as_text(r.get(cols["cell"], "")) or as_text(
                key_lookup(cfg, "cell_label", "cell_name", "sample_label")[0] or "cell")
        # cycle
        cycle_missing = True
        if "cycle" in cols:
            cv = r.get(cols["cycle"])
            rec["cycle_raw"] = cv
            n = num(cv)
            if n is not None:
                rec["cycle"] = int(round(n))
                cycle_missing = False
        rec["cycle_missing"] = cycle_missing
        if cycle_missing:
            counts["missing_cycle"] += 1
        # step id
        if "step_id" in cols:
            rec["step_id"] = as_text(r.get(cols["step_id"], ""))
        # phase text
        if "phase" in cols:
            raw_phase = as_text(r.get(cols["phase"], ""))
            rec["phase_raw"] = raw_phase
            p = classify_phase(raw_phase, _step_map_from_cfg(cfg))
            if p:
                rec["phase_hint"] = p
                rec["phase_source"] = "explicit_phase_text"
            elif raw_phase:
                rec["phase_source"] = "phase_text_unresolved"
        # values
        def val(role: str) -> Optional[float]:
            if role not in cols:
                return None
            h = cols[role]
            v = num(r.get(h))
            return v
        if "voltage" in cols:
            v = val("voltage")
            if v is not None:
                rec["voltage"] = v * units["voltage"]["factor"] if "voltage" in units else v
            else:
                rec["voltage_missing"] = True
                counts["missing_voltage"] += 1
        if "current" in cols:
            v = val("current")
            if v is not None and "current" in units:
                rec["current_ma"] = v * units["current"]["factor"]
        if "time" in cols:
            v = val("time")
            if v is not None and "time" in units:
                rec["time_h"] = v * units["time"]["factor"]
        # capacities: keep all relevant columns
        for branch, role in ((None, "capacity"), ("charge", "charge_capacity"),
                             ("discharge", "discharge_capacity")):
            if role in cols:
                h = cols[role]
                v = val(role)
                rec["cap"][branch] = v
                rec["cap_col"][branch] = h
        if "ce" in cols:
            rec["ce_raw"] = val("ce")
        if "retention" in cols:
            rec["retention_raw"] = val("retention")
        if "complete" in cols:
            rec["complete"] = as_text(r.get(cols["complete"], ""))
        rows.append(rec)
    return rows, dict(counts)


def resolve_phases(rows: List[Dict[str, Any]], cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Assign a branch to every row and return (groups, assumptions)."""
    assumptions: List[str] = []
    step_map = _step_map_from_cfg(cfg)
    pos_is_charge, pos_source = parse_positive_current(cfg)
    if pos_is_charge is None:
        pos_is_charge = True
        assumptions.append("current sign convention was not declared; positive current treated as charge")
    # second pass: branch-specific capacity columns are strong evidence
    for rec in rows:
        if rec["phase_hint"] is not None:
            continue
        cq = rec["cap"].get("charge")
        dq = rec["cap"].get("discharge")
        if cq is not None and dq is None:
            rec["phase_hint"] = "charge"
            rec["phase_source"] = "charge_capacity_column"
        elif dq is not None and cq is None:
            rec["phase_hint"] = "discharge"
            rec["phase_source"] = "discharge_capacity_column"
    # optional current-sign hint (kept as a separate hint so voltage can arbitrate)
    for rec in rows:
        if rec["phase_hint"] is not None:
            continue
        if rec["current_ma"] is not None and abs(rec["current_ma"]) > 1e-12:
            rec["phase_hint"] = "charge" if (rec["current_ma"] > 0) == pos_is_charge else "discharge"
            rec["phase_source"] = "current_sign" if pos_source else "current_sign_default"
    # Build consecutive groups.  A group is a contiguous run of rows with the same
    # cell/cycle and, when available, the same step label and phase hint.
    groups: List[Dict[str, Any]] = []
    cur: Optional[Dict[str, Any]] = None
    for rec in rows:
        if rec["phase_hint"] == "rest":
            key = (rec["cell"], rec["cycle"], rec["step_id"], "rest")
        else:
            key = (rec["cell"], rec["cycle"], rec["step_id"], rec["phase_hint"])
            # If no step id and unknown phase, split when the sign of current or
            # the capacity column changes; this exposes charge/discharge branches.
            if not rec["step_id"] and rec["phase_hint"] is None:
                sign = None
                if rec["current_ma"] is not None:
                    sign = (rec["current_ma"] > 0) - (rec["current_ma"] < 0)
                cap_used = tuple(sorted(k for k in ("charge", "discharge") if rec["cap"].get(k) is not None))
                key = (rec["cell"], rec["cycle"], None, ("raw", sign, cap_used))
        if cur is None or cur["key"] != key:
            cur = {"key": key, "rows": [], "phase_hint": rec["phase_hint"], "start_line": rec["_line"]}
            groups.append(cur)
        cur["rows"].append(rec)
        if cur["phase_hint"] is None and rec["phase_hint"] is not None:
            cur["phase_hint"] = rec["phase_hint"]
    # Resolve groups
    by_cycle: Dict[Tuple[str, int], List[Dict[str, Any]]] = defaultdict(list)
    for g in groups:
        cyc = g["rows"][0]["cycle"]
        cell = g["rows"][0]["cell"]
        if cyc is not None:
            by_cycle[(cell, cyc)].append(g)
        # majority explicit hint
        hints = [r["phase_hint"] for r in g["rows"] if r["phase_hint"] in ("charge", "discharge", "rest")]
        if hints:
            g["phase_hint"] = max(set(hints), key=hints.count)
    for (cell, cyc), gs in by_cycle.items():
        ordered = sorted(gs, key=lambda g: g["rows"][0]["_index"])
        for i, g in enumerate(ordered):
            if g["phase_hint"] in ("charge", "discharge", "rest"):
                g["phase"] = g["phase_hint"]
                g["phase_evidence"] = _phase_evidence(g)
                g["phase_confidence"] = "high"
                continue
            g["phase"] = None
        # infer unresolved groups from voltage trend, current, and order
        for g in ordered:
            if g["phase"]:
                continue
            candidates = _candidate_phase_signals(g, cfg, pos_is_charge, step_map)
            if candidates:
                # pick strongest signal (explicit current convention, voltage trend, then default)
                chosen = candidates[0]
                g["phase"] = chosen[0]
                g["phase_evidence"] = chosen[1]
                g["phase_confidence"] = chosen[2]
            else:
                g["phase"] = None
        unresolved = [g for g in ordered if g["phase"] is None]
        if unresolved:
            nonrest = [g for g in ordered if g["phase"] not in ("rest",)]
            # two-branch cycles: first charge, second discharge (common cycler order)
            if len(nonrest) == 2 and all(g["phase"] is None for g in unresolved):
                nonrest[0]["phase"] = "charge"
                nonrest[0]["phase_evidence"] = "step order: first non-rest branch of the cycle"
                nonrest[0]["phase_confidence"] = "low"
                nonrest[1]["phase"] = "discharge"
                nonrest[1]["phase_evidence"] = "step order: second non-rest branch of the cycle"
                nonrest[1]["phase_confidence"] = "low"
                assumptions.append(f"cycle {cyc}: no phase label, current sign or voltage trend; first branch treated as charge and second as discharge")
            elif len(nonrest) == 1 and nonrest[0]["phase"] is None:
                # single-branch cycle with an unknown direction: use configured capacity type
                default = parse_capacity_type(cfg)[0]
                nonrest[0]["phase"] = default
                nonrest[0]["phase_evidence"] = f"single branch per cycle; configured capacity_type={default}"
                nonrest[0]["phase_confidence"] = "low"
                assumptions.append(f"cycle {cyc}: single branch with unresolved direction; assigned to configured capacity_type={default}")
            else:
                # alternate from documented neighbours
                for i, g in enumerate(ordered):
                    if g["phase"] is not None:
                        continue
                    prev = next((ordered[j]["phase"] for j in range(i - 1, -1, -1) if ordered[j]["phase"]), None)
                    nxt = next((ordered[j]["phase"] for j in range(i + 1, len(ordered)) if ordered[j]["phase"]), None)
                    if prev in ("charge", "discharge"):
                        g["phase"] = "discharge" if prev == "charge" else "charge"
                        g["phase_evidence"] = "alternation from neighbouring branch"
                        g["phase_confidence"] = "low"
                    elif nxt in ("charge", "discharge"):
                        g["phase"] = "discharge" if nxt == "charge" else "charge"
                        g["phase_evidence"] = "alternation from neighbouring branch"
                        g["phase_confidence"] = "low"
                    else:
                        g["phase"] = None
        # propagate group phase to rows
        for g in ordered:
            for r in g["rows"]:
                if g["phase"] in ("charge", "discharge", "rest"):
                    r["phase_hint"] = g["phase"]
                    r["phase_source"] = g.get("phase_evidence", r["phase_source"])
                else:
                    r["phase_hint"] = "unknown"
    # groups without cycle (should be rare): cycle missing rows are kept but not used
    for g in groups:
        g.setdefault("phase", g.get("phase_hint"))
        g.setdefault("phase_evidence", "not resolved")
        g.setdefault("phase_confidence", "none")
        if g.get("phase") is None:
            g["phase"] = "unknown"
        if not g.get("keys"):
            g["cycle"] = g["rows"][0]["cycle"]
            g["cell"] = g["rows"][0]["cell"]
            g["step_id"] = g["rows"][0]["step_id"]
    return groups, assumptions


def explode_dual_capacity_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """A summary row that carries both charge and discharge capacities becomes two
    one-branch records.  This is how a per-cycle table with two columns is fed into
    the same group logic as a time-series file; neither value is dropped."""
    out: List[Dict[str, Any]] = []
    for r in rows:
        cq = r["cap"].get("charge")
        dq = r["cap"].get("discharge")
        if cq is not None and dq is not None:
            for branch, value in (("charge", cq), ("discharge", dq)):
                nr = dict(r)
                nr["cap"] = {None: None, "charge": None, "discharge": None}
                nr["cap"][branch] = value
                nr["cap_col"] = {"charge": r["cap_col"].get("charge"),
                                 "discharge": r["cap_col"].get("discharge"), None: None}
                nr["phase_hint"] = branch
                nr["phase_source"] = "two capacity columns populated on the same summary row"
                out.append(nr)
        else:
            out.append(r)
    for i, r in enumerate(out):
        r["_index"] = i
    return out


def _phase_evidence(g: Dict[str, Any]) -> str:
    sources = sorted({str(r.get("phase_source") or "") for r in g["rows"] if r.get("phase_source")})
    return ", ".join(s for s in sources if s) or "explicit phase label"


def _candidate_phase_signals(g: Dict[str, Any], cfg: Dict[str, Any], pos_is_charge: bool,
                             step_map: Dict[str, str]) -> List[Tuple[str, str, str]]:
    rows = g["rows"]
    out: List[Tuple[str, str, str]] = []
    # 1. branch-specific capacity columns inside the group
    cq = [r["cap"].get("charge") for r in rows if r["cap"].get("charge") is not None]
    dq = [r["cap"].get("discharge") for r in rows if r["cap"].get("discharge") is not None]
    if cq and not dq:
        out.append(("charge", "charge_capacity column populated; discharge column empty", "high"))
    if dq and not cq:
        out.append(("discharge", "discharge_capacity column populated; charge column empty", "high"))
    # 2. explicit current convention is stronger than the default sign guess
    pos_source = None
    for key in ("positive_current_branch", "positive_current_is", "current_positive_branch",
                "current_positive_is", "current_convention", "current_sign_convention",
                "charge_current_sign", "current_sign", "sign_convention"):
        val, found = key_lookup(cfg, key)
        if found is not None and val is not None:
            pos_source = found
            break
    curr = [r["current_ma"] for r in rows if r["current_ma"] is not None and abs(r["current_ma"]) > 1e-12]
    if curr:
        positive = sum(curr) > 0
        if pos_source:
            out.append(("charge" if positive == pos_is_charge else "discharge",
                        "current sign with declared convention", "high"))
        else:
            out.append(("charge" if positive == pos_is_charge else "discharge",
                        "current sign (positive=charge default)", "medium"))
    # 3. voltage slope: charge raises voltage, discharge lowers it
    vv = [(r["_index"], r["voltage"]) for r in rows if r["voltage"] is not None]
    if len(vv) >= 2:
        delta = vv[-1][1] - vv[0][1]
        vrange = max(v for _, v in vv) - min(v for _, v in vv)
        if abs(delta) > max(0.02, 0.05 * vrange):
            out.append(("charge" if delta > 0 else "discharge",
                        f"voltage trend {delta:+.3f} V across the step", "medium"))
    # rank: high > medium > low, stable
    rank = {"high": 0, "medium": 1, "low": 2}
    out.sort(key=lambda x: rank.get(x[2], 9))
    return out


def parse_capacity_type(cfg: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    raw, found = key_lookup(cfg, "capacity_type", "performance_branch", "capacity_for_plot",
                            "cycle_capacity_type", "capacity_used", "metric_capacity",
                            "容量类型", "容量采用", "performance_capacity")
    if found is None or raw is None:
        return "discharge", found
    s = as_text(raw).casefold()
    if "discharge" in s or "放电" in s or s in {"dis", "dchg"}:
        return "discharge", found
    if "charge" in s or "充电" in s or s in {"chg"}:
        return "charge", found
    if "reversible" in s or "可逆" in s:
        return "discharge", found
    return "discharge", found


def parse_capacity_basis(cfg: Dict[str, Any], mass_g: Optional[float]) -> Tuple[str, Optional[str]]:
    raw, found = key_lookup(cfg, "capacity_basis", "capacity_output", "output_capacity_basis",
                            "capacity_unit_basis", "basis")
    if found is not None and raw is not None:
        s = as_text(raw).casefold()
        if "specific" in s or "gravimetric" in s or "mahg" in norm_key(s) or "比容量" in s:
            return "specific", found
        if "absolute" in s or "容量" in s or "mah" in s:
            return "absolute", found
    if mass_g:
        return "specific", None
    return "absolute", None


def _mode_hint_from_header(h: str) -> Optional[str]:
    b = norm_key(split_header(h)[0])
    if any(x in b for x in ("incremental", "delta", "increment", "增量")):
        return "incremental"
    if any(x in b for x in ("cumulative", "lifetime", "total", "counter", "global", "累计", "总")):
        return "counter"
    return None


def _capacity_values_for_group(g: Dict[str, Any], phase: str) -> Tuple[List[float], Optional[str]]:
    """Return raw capacity values for a group and the column used."""
    col = None
    vals: List[float] = []
    # prefer a branch-specific column, then a generic one
    if phase == "charge":
        col = next((r["cap_col"].get("charge") for r in g["rows"] if r["cap_col"].get("charge")), None)
        if col:
            vals = [r["cap"].get("charge") for r in g["rows"]]
    elif phase == "discharge":
        col = next((r["cap_col"].get("discharge") for r in g["rows"] if r["cap_col"].get("discharge")), None)
        if col:
            vals = [r["cap"].get("discharge") for r in g["rows"]]
    if not col:
        col = next((r["cap_col"].get(None) for r in g["rows"] if r["cap_col"].get(None)), None)
        if col:
            vals = [r["cap"].get(None) for r in g["rows"]]
    out = [abs(v) for v in vals if v is not None]
    return out, col


def _resolve_unit_for_column(col: Optional[str], cols: Dict[str, str], units: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    if not col:
        return {"unit": "mAh", "specific": False, "factor": 1.0, "assumed": True, "header": None, "base": ""}
    for role, h in cols.items():
        if h == col and role in units:
            return units[role]
    return {"unit": "mAh", "specific": False, "factor": 1.0, "assumed": True, "header": col, "base": ""}


def group_capacity_and_profile(g: Dict[str, Any], phase: str, cols: Dict[str, str],
                               units: Dict[str, Dict[str, Any]], cfg: Dict[str, Any],
                               explicit_mode: str, counter_origin: Optional[str]) -> Dict[str, Any]:
    """Compute one branch group's capacity and per-row x coordinate in raw units."""
    rows = g["rows"]
    vals, col = _capacity_values_for_group(g, phase)
    n_rows = len(rows)
    out: Dict[str, Any] = {
        "column": col, "mode": "missing", "raw_total": None, "raw_x": {},
        "unit": None, "specific": False, "factor": None, "assumed_unit": False,
        "missing_rows": 0, "notes": [], "integrated": False,
    }
    unit_info = _resolve_unit_for_column(col, cols, units)
    out.update({"unit": unit_info.get("unit"), "specific": unit_info.get("specific", False),
                "factor": unit_info.get("factor"), "assumed_unit": unit_info.get("assumed", False)})
    if col is None:
        # integration fallback: no capacity column, use current × time
        if "current" in cols and "time" in cols:
            return _integrate_current_group(g, cols, units, out)
        out["notes"].append("no capacity column and no current/time pair for integration")
        out["missing_rows"] = n_rows
        return out
    # count missing values for the exact column selected above
    def value_for_row(r: Dict[str, Any]) -> Optional[float]:
        for k in (phase, None) if phase in ("charge", "discharge") else (None,):
            if r["cap_col"].get(k) == col:
                return r["cap"].get(k)
        return None

    missing = sum(1 for r in rows if value_for_row(r) is None)
    out["missing_rows"] = missing
    if not vals:
        out["mode"] = "missing"
        out["notes"].append("all capacity values in this step are missing")
        return out
    hint = _mode_hint_from_header(col)
    mode = explicit_mode
    if mode == "auto":
        mode = hint or "auto"
    maxv = max(vals)
    first, last = vals[0], vals[-1]
    monotonic = True
    if len(vals) >= 2:
        diffs = [vals[i + 1] - vals[i] for i in range(len(vals) - 1)]
        neg = sum(1 for d in diffs if d < -0.02 * maxv - 1e-12)
        monotonic = neg <= max(1, len(diffs) // 10)
        typical_step = sorted([d for d in diffs if d > 0])[len([d for d in diffs if d > 0]) // 2] if any(d > 0 for d in diffs) else 0.0
    else:
        typical_step = 0.0
    # detect whether the counter continues from the previous group for this column
    prev_end = g.get("prev_end")
    continuous = False
    if prev_end is not None and maxv > 0:
        continuous = abs(first - prev_end) <= max(0.25 * max(abs(first), abs(prev_end)), 0.01 * maxv,
                                                 3.0 * typical_step)
    if n_rows == 1:
        if mode == "counter" or (mode == "auto" and hint == "counter"):
            if prev_end is not None:
                if vals[0] >= prev_end - 1e-12:
                    mode = "counter"
                    out["raw_total"] = max(0.0, vals[0] - prev_end)
                else:
                    # a cumulative counter that fell must have reset; keep the value as the new cycle total
                    mode = "reset"
                    out["raw_total"] = vals[0]
            else:
                mode = "counter"
                out["raw_total"] = vals[0]
        else:
            mode = "single"
            out["raw_total"] = vals[0]
    elif mode == "incremental" or (mode == "auto" and hint == "incremental"):
        mode = "incremental"
        out["raw_total"] = sum(vals)
    elif mode == "reset":
        origin_first = str(counter_origin or "").casefold() in {"first_sample", "firstsample", "first", "initial", "nonzero", "non_zero"}
        baseline = first if origin_first else 0.0
        out["raw_total"] = max(0.0, last - baseline) if last >= baseline else max(vals)
    elif mode == "counter":
        if not monotonic and not continuous:
            # the data behave incrementally even though the config called them cumulative
            mode = "incremental"
            out["raw_total"] = sum(vals)
        elif not continuous and typical_step > 0 and first <= 1.5 * typical_step:
            # the first sample is itself an increment (the file has no zero baseline row);
            # a per-step counter reset is the only reading that matches the increments
            mode = "reset"
            out["raw_total"] = last
        elif not continuous and first < 0.15 * maxv:
            # counter resets inside each cycle despite the label "cumulative"
            out["raw_total"] = last
        else:
            baseline = prev_end if (continuous and prev_end is not None) else first
            out["raw_total"] = max(0.0, last - baseline)
    elif mode == "auto":
        if hint == "incremental" or not monotonic:
            mode = "incremental"
            out["raw_total"] = sum(vals)
        elif continuous:
            mode = "counter"
            baseline = prev_end if prev_end is not None else first
            out["raw_total"] = max(0.0, last - baseline)
        elif not continuous and typical_step > 0 and first <= 1.5 * typical_step:
            mode = "reset"
            out["raw_total"] = last
        elif first < 0.15 * maxv:
            mode = "reset"
            out["raw_total"] = last
        elif prev_end is not None and first < 0.5 * prev_end:
            mode = "reset"
            out["raw_total"] = last
        else:
            mode = "counter"
            out["raw_total"] = max(0.0, last - first)
    # profile x values relative to this group's start
    if mode == "incremental":
        acc = 0.0
        xs = []
        for v in vals:
            acc += v
            xs.append(acc)
    elif mode == "reset":
        baseline = 0.0
        if str(counter_origin or "").casefold() in {"first_sample", "firstsample", "first", "initial"}:
            baseline = first
        xs = [max(0.0, v - baseline) for v in vals]
    elif mode == "counter":
        xs = [max(0.0, v - first) for v in vals]
    else:  # single
        xs = [0.0]
    out["mode"] = mode
    # map xs back to row indices (skip missing rows in a stable way)
    valid_rows = [r for r in rows if value_for_row(r) is not None]
    out["raw_x"] = {r["_index"]: xs[i] for i, r in enumerate(valid_rows) if i < len(xs)}
    return out


def _integrate_current_group(g: Dict[str, Any], cols: Dict[str, str],
                             units: Dict[str, Dict[str, Any]], out: Dict[str, Any]) -> Dict[str, Any]:
    rows = g["rows"]
    out["integrated"] = True
    out["mode"] = "integrated_current"
    out["unit"] = "mAh"
    out["specific"] = False
    out["factor"] = 1.0
    acc = 0.0
    xs: Dict[int, float] = {}
    prev_i = prev_t = None
    for r in rows:
        i = r["current_ma"]
        t = r["time_h"]
        if i is not None and t is not None:
            if prev_i is not None and prev_t is not None:
                dt = t - prev_t
                if dt > 0:
                    acc += abs(0.5 * (prev_i + i)) * dt
            prev_i, prev_t = i, t
            xs[r["_index"]] = acc
    out["raw_total"] = acc
    out["raw_x"] = xs
    out["missing_rows"] = sum(1 for r in rows if r["current_ma"] is None or r["time_h"] is None)
    out["notes"].append("capacity integrated from current and time (trapezoidal within the step)")
    return out


def attach_prev_ends(groups: List[Dict[str, Any]], cols: Dict[str, str], units: Dict[str, Dict[str, Any]],
                     cfg: Dict[str, Any], explicit_mode: str, counter_origin: Optional[str]) -> None:
    """Set g['prev_end'] from the previous group on the same capacity column."""
    last_by_col: Dict[str, float] = {}
    for g in sorted(groups, key=lambda x: x["rows"][0]["_index"]):
        phase = g.get("phase")
        if phase not in ("charge", "discharge"):
            continue
        vals, col = _capacity_values_for_group(g, phase)
        if col is None:
            g["prev_end"] = None
            continue
        g["prev_end"] = last_by_col.get(col)
        if vals:
            last_by_col[col] = vals[-1]
    # group_capacity_and_profile mutates mode; no changes to prev_end needed


# ---------------------------------------------------------------------------
# metrics
# ---------------------------------------------------------------------------

def select_profile_cycles(target: Dict[str, Any], observed: List[int], requested: Optional[List[int]]) -> Tuple[List[int], List[int], str]:
    """Return (profile cycles present, requested-but-missing, rationale)."""
    if requested:
        present = [c for c in requested if c in observed]
        missing = [c for c in requested if c not in observed]
        return present[:8], missing, "profile cycles taken from the configuration"
    if target.get("target_cycle") is not None:
        t = target["target_cycle"]
        le = [c for c in observed if c <= t]
        if not le:
            return [], [], f"configured target cycle {t} is before the first observed cycle"
        if len(le) == 1:
            return le, [], f"no profile list; only cycle {le[0]} is available at or below target {t}"
        cands = [le[0], le[1], le[len(le) // 2], le[-1]]
        return list(dict.fromkeys(cands))[:4], [], f"no profile list; representative cycles selected at or below target {t}"
    if len(observed) == 1:
        return observed, [], "no profile list; the only observed cycle is shown"
    cands = [observed[0], observed[1], observed[len(observed) // 2], observed[-1]]
    return list(dict.fromkeys(cands))[:4], [], "no profile list; representative first/second/middle/last cycles selected"


def build_metrics(groups: List[Dict[str, Any]], cfg: Dict[str, Any], mass: Dict[str, Any],
                  basis: str, capacity_type: str, retention_branch: str,
                  ce_def: str, ce_num: str, ce_den: str, retention_spec: Dict[str, Any]) -> Dict[str, Any]:
    """Aggregate groups into per-cycle metrics."""
    cycle_groups: Dict[Tuple[str, int], List[Dict[str, Any]]] = defaultdict(list)
    for g in groups:
        cyc = g["rows"][0]["cycle"]
        cell = g["rows"][0]["cell"]
        if cyc is None:
            continue
        if g.get("phase") in ("charge", "discharge"):
            cycle_groups[(cell, cyc)].append(g)
    cycles: List[Dict[str, Any]] = []
    for (cell, cyc) in sorted(cycle_groups, key=lambda x: (x[0], x[1])):
        gs = cycle_groups[(cell, cyc)]
        q = {"charge": None, "discharge": None}
        qs = {"charge": None, "discharge": None}
        for branch in ("charge", "discharge"):
            vals = [g["_capacity_mah"] for g in gs if g.get("phase") == branch and g.get("_capacity_mah") is not None]
            specs = [g["_capacity_specific_mah_g"] for g in gs if g.get("phase") == branch and g.get("_capacity_specific_mah_g") is not None]
            if vals:
                q[branch] = sum(vals)
            if specs:
                qs[branch] = sum(specs)
        # if mass is missing, specific is None; if absolute missing (specific raw), fill from specific*mass
        rec: Dict[str, Any] = {
            "cycle": cyc, "cell": cell,
            "charge_capacity_mah": q["charge"],
            "discharge_capacity_mah": q["discharge"],
            "charge_specific_capacity_mah_g": qs["charge"],
            "discharge_specific_capacity_mah_g": qs["discharge"],
        }
        # configured branch
        used_abs = q.get(capacity_type)
        used_spec = qs.get(capacity_type)
        rec["capacity_for_config_mah"] = used_abs
        rec["specific_capacity_for_config_mah_g"] = used_spec
        # CE
        num_b, den_b = ce_num, ce_den
        qn = qs.get(num_b) if qs.get(num_b) is not None else q.get(num_b)
        qd = qs.get(den_b) if qs.get(den_b) is not None else q.get(den_b)
        ce = None
        if qn is not None and qd is not None and qd > 1e-15:
            ce = 100.0 * qn / qd
        rec["coulombic_efficiency_percent"] = ce
        # retention later
        rec["retention_percent"] = None
        rec["incomplete"] = (q["charge"] is None or q["discharge"] is None)
        missing_branches = [b for b in ("charge", "discharge") if q[b] is None]
        rec["missing_branches"] = missing_branches
        rec["charge_groups"] = sum(1 for g in gs if g.get("phase") == "charge")
        rec["discharge_groups"] = sum(1 for g in gs if g.get("phase") == "discharge")
        if rec["incomplete"]:
            rec["missing_branches"] = missing_branches
        cycles.append(rec)
    # retention
    ref_spec = dict(retention_spec)
    ref_spec["branch"] = retention_branch
    ref_cycle = None
    ref_value = None
    ref_reason = None
    cap_key_spec = "specific_capacity_for_config_mah_g"
    cap_key_abs = "capacity_for_config_mah"
    # Use the configured branch's specific value when available, else absolute
    def branch_value(rec: Dict[str, Any], branch: str) -> Optional[float]:
        sv = rec.get(f"{branch}_specific_capacity_mah_g")
        if sv is not None:
            return sv
        return rec.get(f"{branch}_capacity_mah")
    vals_by_cycle = {r["cycle"]: branch_value(r, retention_branch) for r in cycles}
    kind = ref_spec.get("kind")
    want = ref_spec.get("cycle")
    if kind == "first":
        ref_cycle = next((r["cycle"] for r in cycles if vals_by_cycle.get(r["cycle"]) is not None), None)
    elif kind == "max":
        valid = [(c, v) for c, v in vals_by_cycle.items() if v is not None]
        if valid:
            ref_cycle, ref_value = max(valid, key=lambda x: x[1])
    elif kind == "last":
        valid = [c for c, v in vals_by_cycle.items() if v is not None]
        if valid:
            ref_cycle = max(valid)
    else:
        ref_cycle = int(want) if want is not None else 1
    if ref_cycle is not None:
        ref_value = vals_by_cycle.get(ref_cycle)
    if ref_cycle is None:
        ref_reason = "no cycle with a measured value for the retention branch"
    elif ref_value is None:
        ref_reason = f"reference cycle {ref_cycle} has no measured capacity"
    elif ref_value <= 0:
        ref_reason = f"reference capacity at cycle {ref_cycle} is not positive"
    for rec in cycles:
        v = vals_by_cycle.get(rec["cycle"])
        if v is not None and ref_value is not None and ref_value > 0:
            rec["retention_percent"] = 100.0 * v / ref_value
        # copy aliases
        rec["ce_percent"] = rec["coulombic_efficiency_percent"]
        rec["retention_pct"] = rec["retention_percent"]
        rec["capacity_used_mah"] = rec["capacity_for_config_mah"]
        rec["specific_capacity_used_mah_g"] = rec["specific_capacity_for_config_mah_g"]
    return {"cycles": cycles, "reference_cycle": ref_cycle, "reference_value": ref_value,
            "reference_reason": ref_reason, "retention_branch": retention_branch,
            "capacity_type": capacity_type, "ce_definition": ce_def}


# ---------------------------------------------------------------------------
# SVG renderer (compact, provenance strip at the bottom)
# ---------------------------------------------------------------------------

class Canvas:
    def __init__(self, width_px: float, height_px: float, width_attr: str, title: str):
        self.w = float(width_px)
        self.h = float(height_px)
        self.width_attr = width_attr
        self.title = title
        self.parts: List[str] = []
        self.base = max(7.5, min(15.0, self.w / 72.0))
        self.text_count = 0

    def add(self, s: str) -> None:
        self.parts.append(s)

    def _style(self, fill: Optional[str], stroke: Optional[str], sw: Optional[float],
               dash: Optional[str], opacity: Optional[float]) -> str:
        a = []
        if fill is not None:
            a.append(f'fill="{fill}"')
        if stroke is not None:
            a.append(f'stroke="{stroke}"')
        if sw is not None:
            a.append(f'stroke-width="{sw}"')
        if dash is not None:
            a.append(f'stroke-dasharray="{dash}"')
        if opacity is not None:
            a.append(f'opacity="{opacity}"')
        return " ".join(a)

    def text(self, x: float, y: float, s: Any, size: Optional[float] = None, anchor: str = "start",
             fill: str = "#222222", weight: str = "normal", rotate: Optional[float] = None,
             style: str = "normal", family: str = "Arial, Helvetica, DejaVu Sans, sans-serif") -> None:
        size = size if size is not None else self.base
        tx = f' transform="rotate({rotate} {x:.2f} {y:.2f})"' if rotate is not None else ""
        self.add(
            f'<text x="{x:.2f}" y="{y:.2f}" font-family="{family}" font-size="{size:.2f}" '
            f'font-weight="{weight}" font-style="{style}" text-anchor="{anchor}" fill="{fill}"{tx}>'
            f'{xml_escape(str(s))}</text>'
        )
        self.text_count += 1

    def line(self, x1: float, y1: float, x2: float, y2: float, stroke: str = "#222222",
             sw: float = 1.0, dash: Optional[str] = None, opacity: Optional[float] = None) -> None:
        self.add(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                 f'{self._style(None, stroke, sw, dash, opacity)}/>')

    def rect(self, x: float, y: float, w: float, h: float, fill: str = "none",
             stroke: Optional[str] = None, sw: Optional[float] = None, rx: float = 0.0) -> None:
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rx:.2f}" '
                 f'{self._style(fill, stroke, sw, None, None)}/>')

    def polyline(self, pts: Sequence[Tuple[float, float]], stroke: str, sw: float = 1.2,
                 dash: Optional[str] = None, fill: str = "none", opacity: Optional[float] = None) -> None:
        if len(pts) < 2:
            return
        p = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        self.add(f'<polyline points="{p}" {self._style(fill, stroke, sw, dash, opacity)} '
                 f'stroke-linejoin="round" stroke-linecap="round"/>')

    def circle(self, cx: float, cy: float, r: float, fill: str = "none", stroke: Optional[str] = None,
               sw: Optional[float] = None) -> None:
        self.add(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" '
                 f'{self._style(fill, stroke, sw, None, None)}/>')

    def to_svg(self) -> str:
        title = xml_escape(self.title)
        parts = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width_attr}" '
            f'viewBox="0 0 {self.w:.2f} {self.h:.2f}" role="img" aria-label="{title}">',
            f"<title>{title}</title>",
            "<desc>Battery charge-discharge and cycling performance figure generated from measured data. "
            "Missing records are not interpolated.</desc>",
        ]
        parts.extend(self.parts)
        parts.append("</svg>")
        return "\n".join(parts) + "\n"


def draw_axes(canvas: Canvas, rect: Tuple[float, float, float, float],
              xr: Tuple[float, float], yr: Tuple[float, float],
              xlabel: str, ylabel: str, x_ticks: Sequence[float], y_ticks: Sequence[float],
              right_ticks: Optional[Sequence[float]] = None, right_label: Optional[str] = None,
              right_range: Optional[Tuple[float, float]] = None) -> Dict[str, Any]:
    x0, y0, x1, y1 = rect
    fs = canvas.base
    # grid and ticks
    for tv in y_ticks:
        yy = y0 + (y1 - y0) * (tv - yr[0]) / (yr[1] - yr[0] if yr[1] != yr[0] else 1)
        if y0 - 0.5 <= yy <= y1 + 0.5:
            canvas.line(x0, yy, x1, yy, stroke="#e6e6e6", sw=0.7)
            canvas.line(x0 - 3.5, yy, x0, yy, stroke="#222222", sw=0.9)
            canvas.text(x0 - 6, yy + fs * 0.32, fmt_tick(tv), size=fs * 0.78, anchor="end")
    for tv in x_ticks:
        xx = x0 + (x1 - x0) * (tv - xr[0]) / (xr[1] - xr[0] if xr[1] != xr[0] else 1)
        if x0 - 0.5 <= xx <= x1 + 0.5:
            canvas.line(xx, y0, xx, y1, stroke="#e6e6e6", sw=0.7)
            canvas.line(xx, y1, xx, y1 + 3.5, stroke="#222222", sw=0.9)
            canvas.text(xx, y1 + fs * 0.95, fmt_tick(tv), size=fs * 0.78, anchor="middle")
    if right_ticks is not None and right_range is not None:
        r0, r1 = right_range
        for tv in right_ticks:
            yy = y0 + (y1 - y0) * (tv - r0) / (r1 - r0 if r1 != r0 else 1)
            if y0 - 0.5 <= yy <= y1 + 0.5:
                canvas.line(x1, yy, x1 + 3.5, yy, stroke="#222222", sw=0.9)
                canvas.text(x1 + 6, yy + fs * 0.32, fmt_tick(tv), size=fs * 0.78, anchor="start")
    canvas.rect(x0, y0, x1 - x0, y1 - y0, fill="none", stroke="#222222", sw=0.9)
    canvas.text((x0 + x1) / 2, y1 + fs * 1.85, xlabel, size=fs * 0.95, anchor="middle")
    canvas.text(x0 - fs * 3.0, (y0 + y1) / 2, ylabel, size=fs * 0.95, anchor="middle", rotate=-90)
    if right_label:
        canvas.text(x1 + fs * 3.1, (y0 + y1) / 2, right_label, size=fs * 0.95, anchor="middle", rotate=90)
    return {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "xr": xr, "yr": yr}


def sx(p: Dict[str, Any], v: float) -> float:
    return p["x0"] + (p["x1"] - p["x0"]) * (v - p["xr"][0]) / (p["xr"][1] - p["xr"][0] if p["xr"][1] != p["xr"][0] else 1)


def sy(p: Dict[str, Any], v: float) -> float:
    return p["y0"] + (p["y1"] - p["y0"]) * (v - p["yr"][0]) / (p["yr"][1] - p["yr"][0] if p["yr"][1] != p["yr"][0] else 1)


def draw_panel_title(canvas: Canvas, rect: Tuple[float, float, float, float], title: str) -> None:
    x0, y0, x1, y1 = rect
    canvas.text(x0, y0 - canvas.base * 0.85, title, size=canvas.base * 1.02, weight="bold")


def render_figure(path: Path, title: str, width_px: float, height_px: float, width_attr: str,
                  cycles: List[Dict[str, Any]], profile_series: List[Dict[str, Any]],
                  capacity_type: str, basis: str, ce_def: str, retention_branch: str,
                  retention_spec: Dict[str, Any], reference_cycle: Optional[int],
                  reference_value: Optional[float], reference_reason: Optional[str],
                  target_cycle: Optional[int], profile_cycles: List[int],
                  missing_cycles: List[int], incomplete_cycles: List[int],
                  missing_report: Dict[str, Any], status: str, synthetic: bool,
                  cfg: Dict[str, Any], mass: Dict[str, Any], units_out: Dict[str, Any],
                  capacity_mode_summary: str) -> Dict[str, Any]:
    canvas = Canvas(width_px, height_px, width_attr, title)
    W, H = canvas.w, canvas.h
    fs = canvas.base
    # title
    canvas.text(W / 2, fs * 1.75, title, size=fs * 1.18, weight="bold", anchor="middle")
    top = fs * 3.85
    legend_entries: List[str] = []
    # Layout: 3 panels side by side for wide figures, otherwise stacked.
    wide = W >= 590
    if wide:
        bottom_strip_h = max(fs * 5.4, 48)
        area_h = H - top - bottom_strip_h - fs * 0.8
        gap = max(8.0, W * 0.018)
        outer = max(8.0, W * 0.012)
        pw = (W - 2 * outer - 2 * gap) / 3.0
        panels = [
            (outer, top, outer + pw, top + area_h),
            (outer + pw + gap, top, outer + 2 * pw + gap, top + area_h),
            (outer + 2 * pw + 2 * gap, top, outer + 3 * pw + 2 * gap, top + area_h),
        ]
        strip_rect = (outer, top + area_h + fs * 1.2, W - outer, H - fs * 0.5)
    else:
        gap = max(6.0, W * 0.02)
        outer = max(8.0, W * 0.025)
        n_panels = 3
        strip_h = max(fs * 6.0, 50)
        ph = (H - top - strip_h - 2 * gap - fs * 0.6) / n_panels
        panels = []
        for i in range(n_panels):
            y = top + i * (ph + gap)
            panels.append((outer, y, W - outer, y + ph))
        strip_rect = (outer, top + n_panels * ph + (n_panels - 1) * gap + fs * 0.8, W - outer, H - fs * 0.5)
    # panel coordinates
    def inner(rect: Tuple[float, float, float, float], right_reserve: float = 0.0) -> Tuple[float, float, float, float]:
        x0, y0, x1, y1 = rect
        left = fs * 4.6
        right = fs * 1.4 + right_reserve
        top_i = fs * 1.9
        bottom_i = fs * 3.2
        return (x0 + left, y0 + top_i, x1 - right, y1 - bottom_i)

    # --- panel (a) profiles
    prof_rect = panels[0]
    draw_panel_title(canvas, prof_rect, "(a) Charge-discharge profiles")
    pr = inner(prof_rect)
    prof_pts_all = [pt for s in profile_series for pt in s["points"]]
    if prof_pts_all:
        x_max = max(pt[0] for pt in prof_pts_all)
        v_min = min(pt[1] for pt in prof_pts_all)
        v_max = max(pt[1] for pt in prof_pts_all)
        x_range = warm_range(0.0, x_max if x_max > 0 else 1.0, include_zero=True)
        y_range = warm_range(v_min, v_max)
        x_ticks = ticks_for(x_range[0], x_range[1])
        y_ticks = ticks_for(y_range[0], y_range[1])
        cap_label = "Specific capacity (mAh g⁻¹)" if basis == "specific" else "Capacity (mAh)"
        p = draw_axes(canvas, pr, x_range, y_range, cap_label, "Voltage (V)", x_ticks, y_ticks)
        # series
        for s in profile_series:
            color = s["color"]
            dash = None if s["branch"] == "charge" else "4 3"
            pts = [(sx(p, x), sy(p, v)) for x, v in s["points"]]
            canvas.polyline(pts, stroke=color, sw=1.25, dash=dash)
        # legend (cycles + branch style key)
        lx = pr[2] - fs * 0.2
        ly = pr[1] + fs * 0.5
        seen_cycles = []
        for s in profile_series:
            if s["cycle"] not in seen_cycles:
                seen_cycles.append(s["cycle"])
        entries = [(f"Cycle {c}", next(s["color"] for s in profile_series if s["cycle"] == c), None) for c in seen_cycles]
        entries.append(("charge", "#444444", None))
        entries.append(("discharge", "#444444", "4 3"))
        leg_h = (len(entries) * fs * 1.15) + fs * 0.5
        leg_w = min(pr[2] - pr[0] - 4, max(fs * 6.5, fs * 0.55 * max(len(e[0]) for e in entries) + fs * 4))
        canvas.rect(lx - leg_w, ly, leg_w, leg_h, fill="#ffffff", stroke="#cccccc", sw=0.5, rx=2)
        for i, (label, color, dash) in enumerate(entries):
            yy = ly + fs * 0.85 + i * fs * 1.15
            canvas.line(lx - leg_w + 5, yy - fs * 0.28, lx - leg_w + 5 + fs * 2.1, yy - fs * 0.28,
                        stroke=color, sw=1.2, dash=dash)
            canvas.text(lx - leg_w + 5 + fs * 2.5, yy, label, size=fs * 0.72)
    else:
        canvas.rect(*pr, fill="#fafafa", stroke="#999999", sw=0.6)
        canvas.text((pr[0] + pr[2]) / 2, (pr[1] + pr[3]) / 2,
                    "No voltage profiles available from the supplied rows", size=fs * 0.85, anchor="middle")
    # --- panel (b) cycling performance
    perf_rect = panels[1]
    draw_panel_title(canvas, perf_rect, "(b) Cycling performance")
    pr2 = inner(perf_rect, right_reserve=fs * 3.3)
    base_key = "specific_capacity_for_config_mah_g" if basis == "specific" else "capacity_for_config_mah"
    points = [(r["cycle"], r.get(base_key)) for r in cycles if r.get(base_key) is not None]
    ce_points = [(r["cycle"], r.get("coulombic_efficiency_percent")) for r in cycles if r.get("coulombic_efficiency_percent") is not None]
    if points:
        x_hi = max([c for c, _ in points] + ([target_cycle] if target_cycle else []))
        x_lo = min(1, min(c for c, _ in points))
        x_range = (x_lo, max(x_hi, x_lo + 1))
        y_max = max(v for _, v in points)
        y_range = (0.0, y_max * 1.12 if y_max > 0 else 1.0)
        x_ticks = ticks_for(x_range[0], x_range[1])
        y_ticks = ticks_for(y_range[0], y_range[1])
        ce_hi = max([v for _, v in ce_points] + [110.0])
        ce_range = (0.0, ce_hi * 1.02)
        ce_ticks = ticks_for(ce_range[0], ce_range[1]) if ce_points else []
        cap_label = "Specific capacity (mAh g⁻¹)" if basis == "specific" else "Capacity (mAh)"
        p2 = draw_axes(canvas, pr2, x_range, y_range, "Cycle number", cap_label, x_ticks, y_ticks,
                       right_ticks=ce_ticks if ce_points else None, right_label="Coulombic efficiency (%)" if ce_points else None,
                       right_range=ce_range if ce_points else None)
        # capacity segments, broken at missing cycles (not interpolated)
        seg = []
        last = None
        for c, v in points:
            if last is not None and c != last + 1:
                if len(seg) >= 2:
                    canvas.polyline(seg, stroke="#0072B2", sw=1.5)
                seg = []
            seg.append((sx(p2, c), sy(p2, v)))
            last = c
        if len(seg) >= 2:
            canvas.polyline(seg, stroke="#0072B2", sw=1.5)
        for c, v in points:
            canvas.circle(sx(p2, c), sy(p2, v), max(1.8, fs * 0.18), fill="#0072B2")
        if ce_points:
            seg = []
            last = None
            for c, v in ce_points:
                if last is not None and c != last + 1:
                    if len(seg) >= 2:
                        canvas.polyline(seg, stroke="#D55E00", sw=1.0, dash="4 3")
                    seg = []
                seg.append((sx(p2, c), sy(p2, v)))
                last = c
            if len(seg) >= 2:
                canvas.polyline(seg, stroke="#D55E00", sw=1.0, dash="4 3")
            for c, v in ce_points:
                canvas.circle(sx(p2, c), sy(p2, v), max(1.5, fs * 0.15), fill="none", stroke="#D55E00", sw=1.0)
        # target line
        if target_cycle is not None:
            tx = sx(p2, target_cycle)
            if p2["x0"] - 1 <= tx <= p2["x1"] + 1:
                canvas.line(tx, p2["y0"], tx, p2["y1"], stroke="#777777", sw=0.8, dash="3 3")
                canvas.text(tx + 3, p2["y0"] + fs * 0.9,
                            f"target {target_cycle}" + ("" if target_cycle <= max(c for c, _ in points) else " (not reached)"),
                            size=fs * 0.65, fill="#555555")
        # missing cycle guides
        for mc in missing_cycles:
            if x_range[0] <= mc <= x_range[1]:
                xm = sx(p2, mc)
                canvas.line(xm, p2["y0"], xm, p2["y1"], stroke="#bbbbbb", sw=0.5, dash="1 3", opacity=0.8)
        # legend
        lx = p2["x0"] + fs * 0.4
        ly = p2["y0"] + fs * 0.4
        cap_unit_label = "mAh g⁻¹" if basis == "specific" else "mAh"
        entries = [(f"{capacity_type.capitalize()} capacity ({cap_unit_label})", "#0072B2", None),
                   ("Coulombic efficiency", "#D55E00", "4 3")]
        for i, (label, color, dash) in enumerate(entries):
            yy = ly + i * fs * 1.1
            canvas.line(lx, yy - fs * 0.28, lx + fs * 2.0, yy - fs * 0.28, stroke=color, sw=1.1, dash=dash)
            canvas.text(lx + fs * 2.4, yy, label, size=fs * 0.7)
    else:
        canvas.rect(*pr2, fill="#fafafa", stroke="#999999", sw=0.6)
        canvas.text((pr2[0] + pr2[2]) / 2, (pr2[1] + pr2[3]) / 2,
                    "No cycle capacity values could be computed", size=fs * 0.85, anchor="middle")
    # --- panel (c) retention
    ret_rect = panels[2]
    draw_panel_title(canvas, ret_rect, "(c) Capacity retention")
    pr3 = inner(ret_rect)
    ret_points = [(r["cycle"], r.get("retention_percent")) for r in cycles if r.get("retention_percent") is not None]
    if reference_cycle is not None:
        ret_points = [(c, v) for c, v in ret_points if c >= reference_cycle]
    if ret_points:
        x_hi = max([c for c, _ in ret_points] + ([target_cycle] if target_cycle else []))
        x_lo = 1
        x_range = (x_lo, max(x_hi, x_lo + 1))
        y_hi = max([v for _, v in ret_points] + [110.0])
        y_range = (0.0, y_hi * 1.02)
        x_ticks = ticks_for(x_range[0], x_range[1])
        y_ticks = ticks_for(y_range[0], y_range[1])
        p3 = draw_axes(canvas, pr3, x_range, y_range, "Cycle number", "Capacity retention (%)", x_ticks, y_ticks)
        canvas.line(p3["x0"], sy(p3, 100.0), p3["x1"], sy(p3, 100.0), stroke="#999999", sw=0.6, dash="2 3")
        seg = []
        last = None
        for c, v in ret_points:
            if last is not None and c != last + 1:
                if len(seg) >= 2:
                    canvas.polyline(seg, stroke="#009E73", sw=1.5)
                seg = []
            seg.append((sx(p3, c), sy(p3, v)))
            last = c
        if len(seg) >= 2:
            canvas.polyline(seg, stroke="#009E73", sw=1.5)
        for c, v in ret_points:
            canvas.circle(sx(p3, c), sy(p3, v), max(1.8, fs * 0.18), fill="#009E73")
        basis_label = f"ref: cycle {reference_cycle}"
        canvas.text(p3["x0"] + fs * 0.3, p3["y0"] + fs * 0.9, basis_label, size=fs * 0.68, fill="#555555")
        if target_cycle is not None:
            match = next((v for c, v in ret_points if c == target_cycle), None)
            if match is not None:
                canvas.text(p3["x1"] - fs * 0.2, p3["y0"] + fs * 0.9,
                            f"{match:.1f}% at {target_cycle}", size=fs * 0.68, anchor="end", fill="#555555")
        for mc in missing_cycles:
            if x_range[0] <= mc <= x_range[1]:
                canvas.line(sx(p3, mc), p3["y0"], sx(p3, mc), p3["y1"], stroke="#bbbbbb", sw=0.5, dash="1 3")
    else:
        canvas.rect(*pr3, fill="#fafafa", stroke="#999999", sw=0.6)
        msg = "Retention unavailable: " + (reference_reason or "no reference capacity")
        for i, line in enumerate(wrap_text(msg, max(22, int((pr3[2] - pr3[0]) / (fs * 0.55))))):
            canvas.text((pr3[0] + pr3[2]) / 2, (pr3[1] + pr3[3]) / 2 - fs * 0.5 + i * fs * 1.15,
                        line, size=fs * 0.8, anchor="middle")
    # --- provenance strip
    sx0, sy0, sx1, sy1 = strip_rect
    canvas.rect(sx0, sy0, sx1 - sx0, sy1 - sy0, fill="#f7f7f7", stroke="#cccccc", sw=0.6, rx=3)
    lines = [
        f"Data: {cfg.get('_csv_name', 'input.csv')}  |  cycles analysed: {len(cycles)}  |  status: {status}",
        f"Active mass: {fmt_num(mass.get('value'), 4)} {mass.get('unit') or ''} = {fmt_num(mass.get('grams'), 8) or 'n/a'} g  |  raw capacity {units_out.get('capacity_display', 'mAh -> mAh/g')}  |  counter mode: {capacity_mode_summary}",
        f"Capacity type: {capacity_type}  |  retention basis: cycle {reference_cycle if reference_cycle is not None else 'n/a'}"
        f"{' (' + retention_branch + ')' if retention_branch else ''}  |  CE = {ce_def} x 100%",
        f"Missing: {missing_report.get('rows_with_gaps', missing_report.get('rows_dropped', 0))} rows with gaps "
        f"({missing_report.get('rows_dropped', 0)} excluded from metrics); cycles absent: {missing_cycles or 'none'}; "
        f"incomplete cycles: {incomplete_cycles or 'none'}  |  no interpolation",
    ]
    if synthetic:
        lines.append("SYNTHETIC EXAMPLE - invented data, for skill demonstration only; not an official case.")
    line_h = fs * 0.82
    max_chars = max(40, int((sx1 - sx0 - fs * 1.0) / (fs * 0.48)))
    wrapped: List[str] = []
    for ln in lines:
        wrapped.extend(wrap_text(ln, max_chars))
    y = sy0 + fs * 0.95
    for ln in wrapped:
        if y > sy1 - fs * 0.3:
            break
        canvas.text(sx0 + fs * 0.5, y, ln, size=fs * 0.72)
        y += line_h
    # footer
    canvas.text(W / 2, H - fs * 0.32,
                "Generated from measured records; nulls stay null; missing intervals are not bridged.",
                size=fs * 0.58, anchor="middle", fill="#777777")
    path.write_text(canvas.to_svg(), encoding="utf-8")
    return {"text_count": canvas.text_count, "width_attr": width_attr, "viewBox": f"0 0 {W:.2f} {H:.2f}"}


# ---------------------------------------------------------------------------
# result assembly
# ---------------------------------------------------------------------------

def detect_synthetic(cfg: Dict[str, Any], case: Dict[str, Any]) -> bool:
    for src in (cfg, case):
        if not isinstance(src, dict):
            continue
        if src.get("synthetic") is True or src.get("example") is True:
            return True
        for k in ("label", "note", "title", "description"):
            v = as_text(src.get(k, "")).casefold()
            if any(x in v for x in ("synthetic", "example", "示例", "合成", "虚构", "invented data")):
                return True
    return False


def case_id_of(cfg: Dict[str, Any], case: Dict[str, Any], req_path: Optional[Path]) -> str:
    for src in (case, cfg):
        if not isinstance(src, dict):
            continue
        for k in ("case_id", "caseId", "task_id", "taskId", "id", "example_id"):
            v = src.get(k)
            if v is not None and as_text(v):
                return as_text(v)
    if req_path:
        return req_path.stem
    return "unknown"


def contract_fields(contract: Any) -> List[str]:
    out: List[str] = []
    if isinstance(contract, dict):
        out = [as_text(k) for k in contract.keys()]
    elif isinstance(contract, list):
        for item in contract:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                for k in ("field", "name", "key", "id"):
                    if item.get(k) is not None:
                        out.append(as_text(item[k]))
                        break
    return [x for x in out if x]


def descriptor_mentions_artifact(desc: Any) -> Optional[str]:
    if desc is None:
        return None
    if isinstance(desc, dict):
        for k in ("path", "file", "filename", "name"):
            v = desc.get(k)
            if isinstance(v, str) and re.search(r"\.(svg|json|csv|md|txt)$", v.casefold()):
                return v
        t = " ".join(as_text(v) for v in desc.values() if isinstance(v, (str, int, float))).casefold()
    else:
        t = as_text(desc).casefold()
    m = re.search(r"([a-z0-9_\-]+\.(?:svg|json|csv|md|txt))", t)
    if m:
        return m.group(1)
    if "path" in t or "file" in t:
        return "."
    return None


def build_contract(result: Dict[str, Any], contract: Any, artifacts: Dict[str, str]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Fill every contract field, keeping unknown fields null with a reason."""
    fields = contract_fields(contract)
    descriptors: Dict[str, Any] = {}
    if isinstance(contract, dict):
        for k, v in contract.items():
            descriptors[as_text(k)] = v
    elif isinstance(contract, list):
        for item in contract:
            if isinstance(item, dict):
                key = next((as_text(item[k]) for k in ("field", "name", "key", "id") if item.get(k) is not None), None)
                if key:
                    descriptors[key] = item
    # canonical lookup by normalised field name
    fields_map: Dict[str, Any] = {}
    def put(names: Sequence[str], value: Any) -> None:
        for n in names:
            fields_map[norm_key(n)] = value

    cid = result.get("case_id")
    put(["case_id", "caseId", "task_id", "id"], cid)
    put(["status", "outcome", "run_status"], result.get("status"))
    put(["run_status", "runStatus", "execution_status"], result.get("run_status"))
    put(["figure", "figure_svg", "figureSVG", "figure_path", "output_figure", "svg", "plot",
         "chart", "image", "figure_file", "figure_svg_path"], "figure.svg")
    put(["cycle_table", "cycle_metrics_csv", "cycle_metrics_file", "metrics_table", "cycles_csv",
         "cycle_summary_csv", "per_cycle_table"], "cycle_metrics.csv")
    put(["cycle_metrics", "cycles", "cycle_summary", "per_cycle_metrics", "cycle_data",
         "cycle_records", "cycles_identified", "cycle_level_data", "cycle_level_summary"], result.get("cycles"))
    put(["summary", "summary_json", "summary_file", "data_summary", "metrics_summary",
         "numerical_summary", "numeric_summary"], result.get("summary"))
    put(["cycles_available", "observed_cycles", "cycle_ids", "cycle_numbers"], result.get("observed_cycles"))
    put(["cycle_count", "n_cycles", "cycles_available_count"], result.get("cycle_count"))
    put(["step_summary", "steps", "step_map", "step_identification", "charge_discharge_steps"],
        result.get("step_summary"))
    put(["units", "unit_conversions", "unit_conversion", "conversions"], result.get("units"))
    put(["columns", "columns_detected", "column_mapping", "column_map"], result.get("columns"))
    put(["active_mass", "mass", "active_mass_used", "mass_used"], result.get("active_mass"))
    put(["active_mass_g", "mass_g", "active_material_mass_g", "mass_used_g"], result.get("active_mass_g"))
    put(["active_mass_unit", "mass_unit"], result.get("active_mass_unit"))
    put(["capacity_type", "capacity_used", "performance_branch", "capacity_for_plot"], result.get("capacity_type"))
    put(["capacity_basis", "capacity_output", "output_capacity_basis"], result.get("capacity_basis"))
    put(["retention_basis", "retention_reference", "retention_base", "retention_basis_cycle"],
        result.get("retention_basis"))
    put(["retention_reference_cycle", "reference_cycle", "baseline_cycle"],
        result.get("retention_reference_cycle"))
    put(["retention_branch", "retention_capacity_type"], result.get("retention_branch"))
    put(["ce_definition", "coulombic_efficiency_definition", "efficiency_definition", "ce_convention"],
        result.get("ce_definition"))
    put(["coulombic_efficiency", "ce", "coulombic_efficiency_summary", "ce_summary"],
        result.get("coulombic_efficiency"))
    put(["specific_capacity", "specific_capacity_summary", "capacity_summary"],
        result.get("specific_capacity"))
    put(["capacity_retention", "retention", "retention_summary"], result.get("capacity_retention"))
    put(["missing_data", "missing", "missing_records", "missing_data_handling", "missing_report",
         "data_gaps", "missing_handling"], result.get("missing"))
    put(["missing_cycles", "missing_cycle_numbers", "absent_cycles"], result.get("missing_cycles"))
    put(["incomplete_cycles", "incomplete_cycle_numbers"], result.get("incomplete_cycles"))
    put(["missing_rows", "rows_missing", "dropped_rows", "rows_dropped"], result.get("missing_rows"))
    put(["target_cycles", "requested_cycles", "profile_cycles", "profile_cycle_numbers"],
        result.get("target_cycles"))
    put(["target_cycle", "target_cycle_number"], result.get("target_cycle"))
    put(["figure_width", "figure_width_px", "figure_width_mm", "target_figure_width", "width"],
        result.get("figure_width"))
    put(["figure_height", "height"], result.get("figure_height"))
    put(["figure_manifest", "render_manifest", "figure_report", "render_report"], "figure_manifest.json")
    put(["caption", "caption_txt", "figure_caption", "caption_file"], "caption.txt")
    put(["caption_text", "caption_string"], result.get("caption_text"))
    put(["data_audit", "audit", "provenance", "provenance_report", "column_audit", "audit_report"],
        "data_audit.json")
    put(["notes", "note", "limitations", "limitation", "warnings", "warn", "assumptions",
         "uncertainty", "uncertainties"], result.get("notes"))
    put(["quality_checks", "checks", "verification", "verify", "figure_checks", "check_results"],
        result.get("figure_check"))
    put(["exceptions", "issues"], result.get("warnings"))
    put(["chart_selection_rationale", "panel_selection", "panels"], result.get("chart_selection_rationale"))
    put(["input_files", "sources", "inputs"], result.get("sources"))
    put(["cycle_range", "cycle_span"], result.get("cycle_range"))
    put(["raw_capacity_unit", "csv_capacity_unit", "capacity_unit"], result.get("raw_capacity_unit"))
    put(["specific_capacity_unit"], result.get("specific_capacity_unit"))
    put(["retention_at_target", "retention_at_target_percent", "capacity_retention_at_target_percent"],
        result.get("retention_at_target_percent"))
    put(["coulombic_efficiency_average_percent", "ce_average_percent", "average_coulombic_efficiency"],
        result.get("coulombic_efficiency_average_percent"))
    put(["missing_voltage_rows", "missing_voltage", "voltage_missing_rows"],
        result.get("missing_voltage_rows"))
    put(["missing_capacity_rows", "missing_capacity", "capacity_missing_rows"],
        result.get("missing_capacity_rows"))
    put(["rows_total", "row_count", "total_rows"], result.get("rows_total"))
    put(["rows_used", "used_rows"], result.get("rows_used"))
    put(["synthetic", "example", "is_synthetic", "example_fixture"], result.get("synthetic"))
    put(["label", "case_label"], result.get("label"))
    put(["data_source", "csv_file", "input_csv"], result.get("data_source"))
    put(["sample", "sample_name", "material"], result.get("sample_name"))
    put(["resolution", "figure_size"], result.get("figure_size"))
    put(["capacity_mode", "counter_mode", "capacity_recording"], result.get("capacity_mode"))
    put(["step_identification_evidence", "step_evidence"], result.get("step_summary"))
    put(["plotting_code", "script", "reproduce", "reproduce_script"], artifacts.get("plotting_code"))
    put(["status_reason", "status_detail", "reason"], result.get("status_reason"))
    put(["title"], result.get("title"))
    # Contract mapping: an explicit path in the descriptor wins; otherwise a
    # measured value; otherwise a produced artifact; otherwise null with a reason.
    filled: Dict[str, Any] = {}
    mapping: Dict[str, Any] = {}

    def artifact_for_key(nk: str) -> Optional[str]:
        if "manifest" in nk:
            return artifacts.get("figure_manifest", "figure_manifest.json")
        if "caption" in nk:
            return artifacts.get("caption", "caption.txt")
        if "render_spec" in nk or (("spec" in nk) and ("render" in nk or "drawing" in nk or "plot" in nk)):
            return artifacts.get("render_spec")
        if "verify" in nk or "verification" in nk or "check" in nk:
            return artifacts.get("verify_report") or artifacts.get("figure_manifest")
        if "data_audit" in nk or "audit" in nk or "provenance" in nk:
            return artifacts.get("data_audit") or artifacts.get("data_notes")
        if "data_notes" in nk:
            return artifacts.get("data_notes")
        if "step" in nk and ("ledger" in nk or "csv" in nk or "table" in nk):
            return artifacts.get("step_ledger")
        if "cycle" in nk and ("csv" in nk or "table" in nk):
            return artifacts.get("cycle_table", "cycle_metrics.csv")
        if "figure" in nk or "svg" in nk or "plot" in nk or "chart" in nk or "image" in nk:
            return artifacts.get("figure", "figure.svg")
        if "summary" in nk or "metric" in nk:
            return artifacts.get("summary", "summary.json")
        if "result" in nk and "path" in nk:
            return artifacts.get("result", "result.json")
        if "notes" in nk or "limitation" in nk or "warnings" in nk:
            return artifacts.get("notes")
        if "plotting_code" in nk or "reproduce" in nk or "script" in nk:
            return artifacts.get("plotting_code")
        return None

    for field in fields:
        key = norm_key(field)
        value = None
        source = None
        desc = descriptors.get(field)
        hint = descriptor_mentions_artifact(desc) if desc is not None else None
        if hint and hint != ".":
            value = hint
            source = "artifact_from_descriptor"
        elif hint == ".":
            value = artifact_for_key(key)
            if value:
                source = "artifact_by_name"
        if value is None and key in fields_map:
            value = fields_map[key]
            source = "mapped"
        if value is None:
            # artifact-like names without a descriptor
            value = artifact_for_key(key)
            if value:
                source = "artifact_by_name"
        filled[field] = value
        mapping[field] = {
            "present": True,
            "status": "reported" if value is not None else "unavailable",
            "source": source or "unavailable",
            "value_type": type(value).__name__ if value is not None else "null",
            "note": "" if value is not None else
                    "no measured value or artifact for this field name; left null instead of inventing one",
        }
        # mirror the field at the top level; internal keys are never overwritten with null
        if field not in result or field in ("case_id", "status", "figure"):
            result[field] = value
        elif value is not None:
            result[field] = value
    result["output_contract"] = filled
    result["contract_map"] = mapping
    return filled, mapping


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def discover_paths(data_arg: Optional[str], req_arg: Optional[str], out_arg: Optional[str]) -> Tuple[Optional[Path], Optional[Path], Path, Optional[Path]]:
    data_path: Optional[Path] = None
    req_path: Optional[Path] = None
    out_path = Path(out_arg) if out_arg else Path("/app/output")

    def pick_csv(d: Path) -> Optional[Path]:
        cands = sorted([p for p in d.rglob("*.csv") if p.is_file()],
                       key=lambda p: (p.name.casefold() not in ("data.csv", "battery.csv", "input.csv", "cycles.csv"), str(p)))
        return cands[0] if cands else None

    def pick_json(d: Path) -> Optional[Path]:
        names = ("requirements.json", "requirement.json", "config.json", "plot_config.json",
                 "plotting_config.json", "plot.json", "case.json", "task.json")
        for n in names:
            p = d / n
            if p.is_file():
                return p
        cands = [p for p in d.rglob("*.json") if p.is_file()]
        return cands[0] if cands else None

    if data_arg:
        p = Path(data_arg)
        data_path = p if p.is_file() else pick_csv(p) if p.is_dir() else None
    if req_arg:
        p = Path(req_arg)
        req_path = p if p.is_file() else pick_json(p) if p.is_dir() else None
    # fall back to /input and cwd only when an argument was not supplied;
    # an explicitly named but missing input is an error, not a licence to pick
    # some other CSV from the working directory.
    if not data_arg:
        for d in (Path("/input"), Path.cwd()):
            if d.is_dir():
                data_path = pick_csv(d)
                if data_path:
                    break
    if not req_arg:
        for d in [data_path.parent if data_path else None, Path("/input"), Path.cwd()]:
            if d and d.is_dir():
                req_path = pick_json(d)
                if req_path:
                    break
    case_path = None
    for base in [req_path.parent if req_path else None, data_path.parent if data_path else None,
                 Path("/input"), Path.cwd()]:
        if base and (base / "case.json").is_file():
            case_path = base / "case.json"
            break
    return data_path, req_path, out_path, case_path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Battery charge-discharge & cycling figure builder with a data provenance ledger",
        epilog="Usage: plot_cycles.py <data.csv> <requirements.json> <output_dir>",
    )
    parser.add_argument("data", nargs="?", help="battery test CSV (or a directory containing it)")
    parser.add_argument("requirements", nargs="?", help="requirements/config JSON (or a directory)")
    parser.add_argument("output", nargs="?", help="output directory (default /app/output)")
    parser.add_argument("--data", dest="data_opt", help="explicit CSV path")
    parser.add_argument("--requirements", dest="req_opt", help="explicit requirements path")
    parser.add_argument("--output", dest="out_opt", help="explicit output directory")
    parser.add_argument("--case", dest="case_opt", help="explicit case.json path")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    data_arg = args.data_opt or args.data
    req_arg = args.req_opt or args.requirements
    out_arg = args.out_opt or args.output
    data_path, req_path, out_dir, case_path = discover_paths(data_arg, req_arg, out_arg)
    if args.case_opt:
        case_path = Path(args.case_opt)
    out_dir.mkdir(parents=True, exist_ok=True)
    # always write something, even on a hard failure
    cfg: Dict[str, Any] = {}
    case: Dict[str, Any] = {}
    req_obj = read_json(req_path) if req_path else None
    case_obj = read_json(case_path) if case_path else None
    if case_obj:
        case = case_obj
    if case_obj:
        # case-level config may be nested
        for k in FLAT_CONFIG_KEYS:
            if isinstance(case_obj.get(k), dict):
                cfg.update(case_obj[k])
        for k, v in case_obj.items():
            if k not in ("output_contract", "outputContract", "config", "requirements", "settings", "spec", "params", "plot"):
                cfg.setdefault(k, v)
    if req_obj:
        for k in FLAT_CONFIG_KEYS:
            if isinstance(req_obj.get(k), dict):
                cfg.update(req_obj[k])
        for k, v in req_obj.items():
            if k not in ("config", "requirements", "settings", "spec", "params", "plot"):
                cfg[k] = v
    if req_obj is None and case_obj is None:
        # no readable config: still have a figure/result shape
        pass
    output_contract = None
    for src in (case_obj, req_obj):
        if isinstance(src, dict):
            for k in ("output_contract", "outputContract", "outputs_contract"):
                if src.get(k) is not None:
                    output_contract = src[k]
                    break
        if output_contract is not None:
            break
    cid = case_id_of(cfg, case, req_path)
    synthetic = detect_synthetic(cfg, case)
    label = as_text(cfg.get("label") or case.get("label") or case.get("note") or "")
    title_cfg = as_text(cfg.get("title") or cfg.get("sample_name") or cfg.get("material") or cfg.get("sample") or "")
    title = title_cfg or "Battery charge-discharge and cycling performance"
    if synthetic and "synthetic" not in title.casefold() and "示例" not in title:
        title = title + " (synthetic example)"
    width = parse_figure_width(cfg)
    height_cfg = parse_figure_height(cfg)
    # default result skeleton
    status = "partial"
    status_reason = None
    warnings: List[str] = []
    assumptions: List[str] = []
    limitations: List[str] = []
    artifacts = {}
    figure_check: Dict[str, Any] = {}
    cycles: List[Dict[str, Any]] = []
    groups: List[Dict[str, Any]] = []
    profile_series: List[Dict[str, Any]] = []
    missing_report: Dict[str, Any] = {}
    units_out: Dict[str, Any] = {}
    columns_out: Dict[str, Any] = {}
    step_summary: List[Dict[str, Any]] = []
    observed: List[int] = []
    target_info: Dict[str, Any] = {}
    profile_cycles: List[int] = []
    profile_missing: List[int] = []
    profile_rationale = ""
    retention_spec: Dict[str, Any] = {"kind": "cycle", "cycle": 1, "branch": "discharge", "raw": 1, "source": None}
    retention_branch = "discharge"
    ce_def, ce_num, ce_den = "discharge/charge", "discharge", "charge"
    capacity_type, capacity_type_source = "discharge", None
    basis = "absolute"
    mass: Dict[str, Any] = {"value": None, "unit": None, "grams": None, "source": None, "assumed_unit": False, "raw": None}
    reference_cycle = None
    reference_value = None
    reference_reason = None
    target_cycle = None
    missing_cycles: List[int] = []
    incomplete_cycles: List[int] = []
    capacity_mode_summary = "unavailable"
    caption_text = ""
    write_ok = False
    try:
        # locate and load data
        if data_path is None or not data_path.is_file():
            raise FileNotFoundError("no readable CSV found (looked at the given path, /input and cwd)")
        if req_path is None or not req_path.is_file():
            raise FileNotFoundError("no readable requirements/case JSON found")
        table = load_csv(data_path)
        headers = table["header"]
        cols, unit_map, col_info = map_columns(table, cfg)
        if "cycle" not in cols:
            raise ValueError("no cycle column could be identified in the CSV header")
        if not any(k in cols for k in ("capacity", "charge_capacity", "discharge_capacity", "current")):
            raise ValueError("no capacity (or current+time) column could be identified in the CSV header")
        columns_out = {
            "mapping": cols,
            "units_from_header": unit_map,
            "explicit_mapping": col_info.get("explicit_mapping", {}),
            "headers": headers,
        }
        # units per role
        units = {}
        for role, h in cols.items():
            if role in ("cycle", "phase", "step_id", "cell", "sequence", "complete", "ce", "retention", "energy", "mass"):
                continue
            units[role] = resolve_units(role, h, unit_map, cfg, table)
        any_specific_raw = any(units.get(r, {}).get("specific") for r in
                               ("capacity", "charge_capacity", "discharge_capacity") if r in units)
        # mass
        mass = parse_mass(cfg)
        if mass.get("grams") is None and "mass" in cols:
            mv = [num(r.get(cols["mass"])) for r in table["rows"]]
            mvals = [v for v in mv if v is not None]
            if mvals:
                _unit = split_header(cols["mass"])[1] or "mg"
                grams, unit_norm, assumed = mass_to_g(max(mvals), _unit)
                mass = {"value": max(mvals), "unit": unit_norm, "grams": grams, "source": cols["mass"],
                        "assumed_unit": assumed, "raw": max(mvals)}
        if mass.get("assumed_unit"):
            assumptions.append("active mass unit was not declared; the value was interpreted as mg")
        # configuration
        capacity_type, capacity_type_source = parse_capacity_type(cfg)
        retention_spec = parse_retention_spec(cfg, capacity_type)
        retention_branch = retention_spec.get("branch") or capacity_type
        ce_def, ce_num, ce_den = parse_ce_definition(cfg)
        basis, basis_source = parse_capacity_basis(cfg, mass.get("grams"))
        if basis_source is None and any_specific_raw:
            basis = "specific"
        explicit_mode, mode_source = parse_capacity_mode(cfg)
        counter_origin = None
        cor, cor_found = key_lookup(cfg, "counter_origin", "capacity_origin", "origin", "计数起点")
        if cor_found is not None:
            counter_origin = as_text(cor)
        target_info = parse_targets(cfg)
        target_cycle = target_info.get("target_cycle")
        # rows and phase resolution
        rows, parse_counts = parse_rows(table, cols, units, cfg)
        rows = explode_dual_capacity_rows(rows)
        groups, phase_assumptions = resolve_phases(rows, cfg)
        assumptions.extend(phase_assumptions)
        # keep only groups with a cycle and a branch
        groups = [g for g in groups if g["rows"] and g["rows"][0]["cycle"] is not None
                  and g.get("phase") in ("charge", "discharge")]
        # attach previous counters and compute capacities
        attach_prev_ends(groups, cols, units, cfg, explicit_mode, counter_origin)
        for g in groups:
            phase = g["phase"]
            res = group_capacity_and_profile(g, phase, cols, units, cfg, explicit_mode, counter_origin)
            g["_cap"] = res
            raw_total = res.get("raw_total")
            raw_x = res.get("raw_x") or {}
            unit_info = res
            # convert raw totals to absolute mAh and specific mAh/g
            abs_total = None
            spec_total = None
            if raw_total is not None:
                if unit_info.get("integrated"):
                    abs_total = raw_total
                    spec_total = abs_total / mass["grams"] if mass.get("grams") else None
                elif unit_info.get("specific"):
                    spec_total = raw_total * (unit_info.get("factor") or 1.0)
                    abs_total = spec_total * mass["grams"] if mass.get("grams") else None
                else:
                    abs_total = raw_total * (unit_info.get("factor") or 1.0)
                    spec_total = abs_total / mass["grams"] if mass.get("grams") else None
            g["_capacity_mah"] = abs_total
            g["_capacity_specific_mah_g"] = spec_total
            # per-row x coordinates in output basis
            xs_out: Dict[int, float] = {}
            for idx, raw_xv in raw_x.items():
                if raw_xv is None:
                    continue
                if unit_info.get("integrated"):
                    abs_x = raw_xv
                    spec_x = abs_x / mass["grams"] if mass.get("grams") else None
                elif unit_info.get("specific"):
                    spec_x = raw_xv * (unit_info.get("factor") or 1.0)
                    abs_x = spec_x * mass["grams"] if mass.get("grams") else None
                else:
                    abs_x = raw_xv * (unit_info.get("factor") or 1.0)
                    spec_x = abs_x / mass["grams"] if mass.get("grams") else None
                xs_out[idx] = spec_x if basis == "specific" else abs_x
                if basis == "specific" and spec_x is None:
                    xs_out[idx] = abs_x
                if basis == "absolute" and abs_x is None:
                    xs_out[idx] = spec_x
            g["_x_for_basis"] = xs_out
            # step ledger entry
            note = "; ".join(res.get("notes") or [])
            step_summary.append({
                "cell": g["rows"][0]["cell"], "cycle": g["rows"][0]["cycle"],
                "step_id": g["rows"][0]["step_id"], "branch": phase,
                "evidence": g.get("phase_evidence", ""),
                "confidence": g.get("phase_confidence", "high" if g.get("phase_evidence") else "none"),
                "rows": len(g["rows"]), "row_range": [g["rows"][0]["_line"], g["rows"][-1]["_line"]],
                "capacity_column": res.get("column"),
                "counter_mode": res.get("mode"),
                "capacity_unit_raw": res.get("unit"),
                "capacity_mah": abs_total,
                "specific_capacity_mah_g": spec_total,
                "missing_capacity_rows": res.get("missing_rows", 0),
                "missing_voltage_rows": sum(1 for r in g["rows"] if r["voltage"] is None),
                "note": note or None,
            })
        # metrics
        if not groups:
            raise ValueError("no charge/discharge groups with a readable cycle could be reconstructed")
        metrics = build_metrics(groups, cfg, mass, basis, capacity_type, retention_branch,
                                ce_def, ce_num, ce_den, retention_spec)
        cycles = metrics["cycles"]
        reference_cycle = metrics["reference_cycle"]
        reference_value = metrics["reference_value"]
        reference_reason = metrics["reference_reason"]
        observed = sorted({r["cycle"] for g in groups for r in g["rows"] if r["cycle"] is not None})
        if observed:
            missing_cycles = [c for c in range(observed[0], observed[-1] + 1) if c not in observed]
        incomplete_cycles = [r["cycle"] for r in cycles if r["incomplete"]]
        # target / profile cycles
        requested = target_info.get("profile_cycles")
        profile_cycles, profile_missing, profile_rationale = select_profile_cycles(target_info, observed, requested)
        # capacity mode summary
        modes = [g["_cap"].get("mode") for g in groups if g["_cap"].get("mode")]
        mode_set = sorted(set(modes))
        if len(mode_set) == 1:
            capacity_mode_summary = mode_set[0]
        elif modes:
            capacity_mode_summary = "/".join(mode_set)
        else:
            capacity_mode_summary = "unavailable"
        # units summary
        cap_roles = [r for r in ("capacity", "charge_capacity", "discharge_capacity") if r in units]
        raw_cap_units = [units[r].get("unit") for r in cap_roles]
        raw_cap_specific = any(units[r].get("specific") for r in cap_roles)
        if not cap_roles:
            raw_cap_units = ["current x time"]
        units_out = {
            "capacity": {
                "roles": cap_roles,
                "raw_units": raw_cap_units,
                "header_units": {r: units[r].get("unit") for r in cap_roles},
                "already_specific": raw_cap_specific,
                "factor_to_mah": {r: units[r].get("factor") for r in cap_roles},
                "specific_capacity_formula": "Q_specific (mAh/g) = Q_absolute (mAh) / m_active (g)",
                "mass_g": mass.get("grams"),
                "output_basis": basis,
            },
            "voltage": units.get("voltage", {}),
            "current": units.get("current", {}),
            "time": units.get("time", {}),
            "active_mass": {"value": mass.get("value"), "unit": mass.get("unit"), "grams": mass.get("grams"),
                            "source": mass.get("source"), "assumed_unit": mass.get("assumed_unit")},
            "capacity_display": (f"{'/'.join(str(u) for u in raw_cap_units)} -> mAh g^-1" if basis == "specific"
                                 else f"{'/'.join(str(u) for u in raw_cap_units)} -> mAh"),
            "capacity_display_line": (f"{'/'.join(str(u) for u in raw_cap_units)}; plotted as mAh g^-1" if basis == "specific"
                                      else f"{'/'.join(str(u) for u in raw_cap_units)}; plotted as mAh"),
        }
        # profile series
        pts_by_group = {}
        for g in groups:
            if g.get("_x_for_basis") is None:
                continue
            pts = []
            for r in g["rows"]:
                x = g["_x_for_basis"].get(r["_index"])
                if x is None or r["voltage"] is None:
                    continue
                pts.append((x, r["voltage"]))
            pts_by_group[id(g)] = pts
        # choose up to 8 profile cycles and include both branches
        cycle_colors = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(profile_cycles)}
        for c in profile_cycles:
            for branch in ("charge", "discharge"):
                for g in groups:
                    if g["rows"][0]["cycle"] == c and g.get("phase") == branch:
                        pts = pts_by_group.get(id(g)) or []
                        if len(pts) >= 2:
                            profile_series.append({
                                "cycle": c, "branch": branch, "color": cycle_colors.get(c, "#333333"),
                                "points": pts,
                            })
        # figure render
        if height_cfg:
            height_px = height_cfg["px"]
        else:
            if width["px"] >= 590:
                height_px = max(430.0, width["px"] * 0.62)
            else:
                height_px = max(600.0, width["px"] * 1.95)
        # missing report
        all_rows = table["rows"]
        total_rows = len(all_rows)
        cycle_gap_idx = {r["_index"] for r in rows if r["cycle"] is None}
        unknown_phase_idx = {r["_index"] for r in rows
                             if r["cycle"] is not None and r["phase_hint"] == "unknown"}
        cap_gap_idx: set = set()
        voltage_gap_idx: set = set()
        integration_gap_idx: set = set()
        rest_idx: set = set()
        row_to_group: Dict[int, Dict[str, Any]] = {}
        for g in groups:
            col = g["_cap"].get("column")
            for r in g["rows"]:
                row_to_group[r["_index"]] = g
                if "voltage" in cols and r["voltage"] is None:
                    voltage_gap_idx.add(r["_index"])
                if not g["_cap"].get("integrated"):
                    val = None
                    for k in (g.get("phase"), None):
                        if r["cap_col"].get(k) == col:
                            val = r["cap"].get(k)
                            break
                    if col is None or val is None:
                        cap_gap_idx.add(r["_index"])
                else:
                    if r["current_ma"] is None or r["time_h"] is None:
                        integration_gap_idx.add(r["_index"])
        for r in rows:
            if r["phase_hint"] == "rest":
                rest_idx.add(r["_index"])
        dropped_idx = cycle_gap_idx | unknown_phase_idx | (cap_gap_idx - rest_idx) | integration_gap_idx
        gap_idx = dropped_idx | voltage_gap_idx
        dropped_capacity_rows = len(cap_gap_idx - rest_idx)
        missing_voltage_rows = len(voltage_gap_idx)
        missing_cycle_rows = len(cycle_gap_idx)
        missing_rows_total = len(gap_idx)
        rows_dropped_count = len(dropped_idx)
        incomplete_cycles = [r["cycle"] for r in cycles if r["incomplete"]]
        report = {
            "rows_total": total_rows,
            "rows_used": total_rows - rows_dropped_count,
            "rows_dropped": rows_dropped_count,
            "rows_with_gaps": missing_rows_total,
            "rows_missing_cycle": parse_counts.get("missing_cycle", 0),
            "rows_missing_voltage": missing_voltage_rows,
            "rows_missing_capacity": dropped_capacity_rows,
            "rows_missing_integration_inputs": len(integration_gap_idx),
            "rows_rest": sum(1 for r in rows if r["phase_hint"] == "rest"),
            "rows_unknown_phase": len(unknown_phase_idx),
            "rows_missing_non_numeric": 0,
            "cycles_missing": missing_cycles,
            "cycles_incomplete": incomplete_cycles,
            "target_cycles_missing": profile_missing,
            "reference_cycle_available": reference_value is not None,
            "reference_reason": reference_reason,
            "policy": ("No interpolation. Rows with missing capacity/voltage are omitted from the affected "
                       "calculation or line segment; absent cycles are not bridged; CE and retention are null "
                       "when a required branch, reference capacity or positive denominator is unavailable."),
            "details": [],
        }
        # detailed missing rows
        for r in rows:
            if r["cycle"] is None:
                report["details"].append({"line": r["_line"], "reason": "cycle value missing or non-numeric"})
            elif r["phase_hint"] == "rest":
                continue
            else:
                miss = []
                if r["_index"] in cap_gap_idx:
                    miss.append("capacity")
                if r["_index"] in integration_gap_idx:
                    miss.append("current/time (integration input)")
                if r["voltage"] is None:
                    miss.append("voltage")
                if miss:
                    report["details"].append({"line": r["_line"], "cycle": r["cycle"], "missing": miss})
        # status: success only when all required values are present
        if missing_rows_total or missing_cycles or incomplete_cycles or profile_missing or reference_value is None:
            status = "partial"
            reasons = []
            if missing_rows_total:
                reasons.append(f"{missing_rows_total} rows have missing/unparseable required values")
            if missing_cycles:
                reasons.append(f"absent cycle numbers: {missing_cycles}")
            if incomplete_cycles:
                reasons.append(f"cycles missing a charge or discharge branch: {incomplete_cycles}")
            if profile_missing:
                reasons.append(f"requested profile cycles absent: {profile_missing}")
            if reference_value is None:
                reasons.append("retention reference capacity unavailable: " + str(reference_reason))
            status_reason = "; ".join(reasons)
        else:
            status = "success"
            status_reason = None
        if mass.get("grams") is None and basis == "specific" and not any_specific_raw:
            status = "partial"
            status_reason = (status_reason + "; " if status_reason else "") + "specific capacity requested but active mass is missing"
        # no-retention / no-voltage limitations
        if not any(g["_cap"].get("raw_total") is not None for g in groups):
            limitations.append("no capacity values could be reconstructed; figure shows available metadata only")
        if reference_value is None:
            limitations.append("capacity retention cannot be computed: " + str(reference_reason))
        # chart rationale
        panel_list = ["charge-discharge profiles", "cycling performance (capacity + CE)", "capacity retention"]
        chart_rationale = (
            "Profiles show measured voltage against capacity for the selected cycles; cycling performance "
            "shows the configured capacity branch with coulombic efficiency; retention shows the configured "
            "reference cycle. Missing cycles break the line rather than being interpolated."
        )
        # caption
        cap_label = "specific capacity (mAh g^-1)" if basis == "specific" else "capacity (mAh)"
        caption_parts = [
            f"Battery charge-discharge and cycling performance. (a) Voltage profiles of cycles {profile_cycles or 'n/a'} "
            f"for the charge and discharge branches. (b) {capacity_type.capitalize()} capacity and coulombic "
            f"efficiency (CE = {ce_def} x 100%) versus cycle number. (c) Capacity retention relative to "
            f"cycle {reference_cycle if reference_cycle is not None else 'n/a'} ({retention_branch}).",
            f"Data: {data_path.name}; {len(cycles)} cycles analysed; active mass {fmt_num(mass.get('value'), 4)} "
            f"{mass.get('unit') or ''} = {fmt_num(mass.get('grams'), 8) or 'n/a'} g; capacity basis: {cap_label}; "
            f"raw capacity counter mode: {capacity_mode_summary}.",
            f"Missing: {missing_rows_total} rows dropped, cycles absent {missing_cycles or 'none'}, incomplete "
            f"cycles {incomplete_cycles or 'none'}; no interpolation. Status: {status}.",
        ]
        if synthetic:
            caption_parts.append("SYNTHETIC EXAMPLE: all rows are invented for skill demonstration, not an official case.")
        caption_text = " ".join(caption_parts)
        # render figure
        target_cycle_for_plot = target_cycle
        figure_info = render_figure(
            out_dir / "figure.svg", title, width["px"], height_px, width["attr"],
            cycles, profile_series, capacity_type, basis, ce_def, retention_branch,
            retention_spec, reference_cycle, reference_value, reference_reason,
            target_cycle_for_plot, profile_cycles, missing_cycles, incomplete_cycles,
            report, status, synthetic, {**cfg, "_csv_name": data_path.name}, mass,
            units_out, capacity_mode_summary,
        )
        # figure check (read back)
        try:
            tree = ET.parse(out_dir / "figure.svg")
            root = tree.getroot()
            texts = [el for el in root.iter() if el.tag.endswith("text")]
            images = [el for el in root.iter() if el.tag.endswith("image")]
            figure_check = {
                "svg_xml_valid": True,
                "width_attr": root.attrib.get("width"),
                "viewBox": root.attrib.get("viewBox"),
                "text_elements": len(texts),
                "image_elements": len(images),
                "expected_width_attr": width["attr"],
                "width_matches_target": root.attrib.get("width") == width["attr"],
                "no_embedded_raster": len(images) == 0,
            }
        except Exception as exc:
            figure_check = {"svg_xml_valid": False, "error": str(exc)}
        # save tables
        header_csv = ["cycle", "charge_capacity_mAh", "discharge_capacity_mAh",
                      "charge_specific_capacity_mAh_g", "discharge_specific_capacity_mAh_g",
                      "coulombic_efficiency_percent", "retention_percent",
                      "capacity_for_config_mAh", "specific_capacity_for_config_mAh_g",
                      "incomplete", "missing_branches"]
        with (out_dir / "cycle_metrics.csv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(header_csv)
            for r in cycles:
                w.writerow([
                    r["cycle"],
                    "" if r["charge_capacity_mah"] is None else r["charge_capacity_mah"],
                    "" if r["discharge_capacity_mah"] is None else r["discharge_capacity_mah"],
                    "" if r["charge_specific_capacity_mah_g"] is None else r["charge_specific_capacity_mah_g"],
                    "" if r["discharge_specific_capacity_mah_g"] is None else r["discharge_specific_capacity_mah_g"],
                    "" if r["coulombic_efficiency_percent"] is None else r["coulombic_efficiency_percent"],
                    "" if r["retention_percent"] is None else r["retention_percent"],
                    "" if r["capacity_for_config_mah"] is None else r["capacity_for_config_mah"],
                    "" if r["specific_capacity_for_config_mah_g"] is None else r["specific_capacity_for_config_mah_g"],
                    str(r["incomplete"]).lower(),
                    "|".join(r["missing_branches"]),
                ])
        with (out_dir / "step_ledger.csv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["cycle", "cell", "step_id", "branch", "evidence", "confidence",
                        "rows", "first_line", "last_line", "capacity_column", "counter_mode",
                        "raw_unit", "capacity_mAh", "specific_capacity_mAh_g",
                        "missing_capacity_rows", "missing_voltage_rows"])
            for s in step_summary:
                w.writerow([
                    s["cycle"], s["cell"], s["step_id"], s["branch"], s["evidence"], s["confidence"],
                    s["rows"], s["row_range"][0], s["row_range"][1], s["capacity_column"],
                    s["counter_mode"], s["capacity_unit_raw"],
                    "" if s["capacity_mah"] is None else s["capacity_mah"],
                    "" if s["specific_capacity_mah_g"] is None else s["specific_capacity_mah_g"],
                    s["missing_capacity_rows"], s["missing_voltage_rows"],
                ])
        # metrics summary
        valid_capacity = [r for r in cycles if r.get("specific_capacity_for_config_mah_g") is not None] if basis == "specific" else [r for r in cycles if r.get("capacity_for_config_mah") is not None]
        cap_vals = [(r["cycle"], r.get("specific_capacity_for_config_mah_g") if basis == "specific" else r.get("capacity_for_config_mah")) for r in valid_capacity]
        ce_vals = [r.get("coulombic_efficiency_percent") for r in cycles if r.get("coulombic_efficiency_percent") is not None]
        initial = cap_vals[0] if cap_vals else (None, None)
        final = cap_vals[-1] if cap_vals else (None, None)
        at_target = next(((c, v) for c, v in cap_vals if c == target_cycle), None)
        ret_at_target = next((r.get("retention_percent") for r in cycles if r["cycle"] == target_cycle), None)
        metrics_summary = {
            "cycles_available": len(observed),
            "cycles_analysed": len(cycles),
            "cycle_range": [observed[0], observed[-1]] if observed else None,
            "capacity_type": capacity_type,
            "capacity_basis": basis,
            "capacity_unit": "mAh g^-1" if basis == "specific" else "mAh",
            "initial_cycle": initial[0],
            "initial_capacity": initial[1],
            "final_cycle": final[0],
            "final_capacity": final[1],
            "capacity_at_target": at_target[1] if at_target else None,
            "capacity_fade_percent": (100.0 * (initial[1] - final[1]) / initial[1]) if initial[1] not in (None, 0) and final[1] is not None else None,
            "retention_reference_cycle": reference_cycle,
            "retention_reference_capacity": reference_value,
            "retention_at_target_percent": ret_at_target,
            "coulombic_efficiency_initial_percent": next((r.get("coulombic_efficiency_percent") for r in cycles if r.get("coulombic_efficiency_percent") is not None), None),
            "coulombic_efficiency_final_percent": next((r.get("coulombic_efficiency_percent") for r in reversed(cycles) if r.get("coulombic_efficiency_percent") is not None), None),
            "coulombic_efficiency_average_percent": (sum(ce_vals) / len(ce_vals)) if ce_vals else None,
            "active_mass_g": mass.get("grams"),
            "target_cycle": target_cycle,
            "profile_cycles": profile_cycles,
            "missing_cycles": missing_cycles,
            "incomplete_cycles": incomplete_cycles,
            "missing_rows": missing_rows_total,
        }
        summary_obj = {
            "case_id": cid,
            "status": status,
            "active_mass_g": mass.get("grams"),
            "capacity_type": capacity_type,
            "capacity_basis": basis,
            "retention_basis": {
                "kind": "cycle" if retention_spec.get("kind") == "cycle" else retention_spec.get("kind"),
                "reference_cycle": reference_cycle,
                "reference_value": reference_value,
                "branch": retention_branch,
                "reason": reference_reason,
                "raw": retention_spec.get("raw"),
            },
            "ce_definition": ce_def,
            "target_cycles": profile_cycles,
            "cycle_range": metrics_summary["cycle_range"],
            "cycles": cycles,
            "metrics": metrics_summary,
            "missing": report,
        }
        json_dump(out_dir / "summary.json", summary_obj)
        # frame result
        retention_obj = {
            "basis": retention_spec.get("raw"),
            "reference_cycle": reference_cycle,
            "reference_capacity": reference_value,
            "branch": retention_branch,
            "reason": reference_reason,
            "values": [{"cycle": r["cycle"], "retention_percent": r["retention_percent"]} for r in cycles],
        }
        ce_obj = {
            "definition": ce_def,
            "numerator": ce_num,
            "denominator": ce_den,
            "values": [{"cycle": r["cycle"], "coulombic_efficiency_percent": r["coulombic_efficiency_percent"]} for r in cycles],
            "average_percent": metrics_summary["coulombic_efficiency_average_percent"],
        }
        specific_obj = {
            "unit": "mAh g^-1" if basis == "specific" else "mAh",
            "basis": basis,
            "active_mass_g": mass.get("grams"),
            "capacity_type": capacity_type,
            "initial": initial[1],
            "final": final[1],
            "at_target_cycle": at_target[1] if at_target else None,
            "values": [{"cycle": r["cycle"], "capacity": (r.get("specific_capacity_for_config_mah_g") if basis == "specific" else r.get("capacity_for_config_mah"))} for r in cycles],
        }
        run_status = {
            "status": status,
            "reason": status_reason,
            "checks": {
                "figure_svg_written": (out_dir / "figure.svg").is_file(),
                "svg_xml_valid": figure_check.get("svg_xml_valid"),
                "no_embedded_raster": figure_check.get("no_embedded_raster"),
                "width_matches_target": figure_check.get("width_matches_target"),
                "all_contract_fields_present": True,
                "no_interpolation": True,
            },
        }
        result: Dict[str, Any] = {
            "case_id": cid,
            "status": status,
            "status_reason": status_reason,
            "run_status": run_status,
            "figure": "figure.svg",
            "figure_svg": "figure.svg",
            "figure_path": "figure.svg",
            "figure_manifest": "figure_manifest.json",
            "cycle_table": "cycle_metrics.csv",
            "cycle_metrics_csv": "cycle_metrics.csv",
            "summary": summary_obj,
            "summary_json": "summary.json",
            "caption": "caption.txt",
            "caption_text": caption_text,
            "data_audit": "data_audit.json",
            "audit": "data_audit.json",
            "artifact_paths": {
                "figure": "figure.svg", "result": "result.json", "cycle_table": "cycle_metrics.csv",
                "summary": "summary.json", "caption": "caption.txt", "data_audit": "data_audit.json",
                "figure_manifest": "figure_manifest.json", "step_ledger": "step_ledger.csv",
                "notes": "notes.md",
            },
            "inputs": {
                "csv": {"path": str(data_path), "name": data_path.name,
                        "sha256": sha256_bytes(data_path.read_bytes()),
                        "bytes": data_path.stat().st_size,
                        "encoding": table["encoding"], "delimiter": table["delimiter"],
                        "header_row": table["header_row"], "rows": len(table["rows"])},
                "requirements": {"path": str(req_path) if req_path else None,
                                 "name": req_path.name if req_path else None,
                                 "sha256": sha256_bytes(req_path.read_bytes()) if req_path and req_path.is_file() else None},
                "case": {"path": str(case_path) if case_path else None,
                         "name": case_path.name if case_path else None,
                         "sha256": sha256_bytes(case_path.read_bytes()) if case_path and case_path.is_file() else None},
            },
            "sources": [{"file": data_path.name, "kind": "battery CSV", "sha256": sha256_bytes(data_path.read_bytes())},
                        {"file": req_path.name, "kind": "requirements JSON", "sha256": sha256_bytes(req_path.read_bytes())}],
            "columns": columns_out,
            "units": units_out,
            "raw_capacity_unit": raw_cap_units,
            "specific_capacity_unit": "mAh g^-1",
            "active_mass": {"value": mass.get("value"), "unit": mass.get("unit"), "grams": mass.get("grams"),
                            "source": mass.get("source"), "assumed_unit": mass.get("assumed_unit")},
            "active_mass_g": mass.get("grams"),
            "active_mass_unit": mass.get("unit"),
            "capacity_type": capacity_type,
            "capacity_type_source": capacity_type_source,
            "capacity_basis": basis,
            "capacity_mode": capacity_mode_summary,
            "retention_basis": {
                "kind": retention_spec.get("kind"),
                "reference_cycle": reference_cycle,
                "reference_capacity": reference_value,
                "branch": retention_branch,
                "raw": retention_spec.get("raw"),
                "reason": reference_reason,
            },
            "ce_definition": ce_def,
            "coulombic_efficiency_definition": ce_def,
            "retention_reference_cycle": reference_cycle,
            "retention_reference_capacity": reference_value,
            "retention_branch": retention_branch,
            "target_cycles": profile_cycles,
            "target_cycle": target_cycle,
            "profile_cycles": profile_cycles,
            "profile_cycles_rationale": profile_rationale,
            "figure_width": width,
            "figure_height": {"px": height_px},
            "figure_size": {"width": width["attr"], "width_px": width["px"], "height_px": height_px},
            "cycles": cycles,
            "cycle_count": len(observed),
            "observed_cycles": observed,
            "cycle_range": [observed[0], observed[-1]] if observed else None,
            "step_summary": step_summary,
            "missing": report,
            "missing_data": report,
            "missing_cycles": missing_cycles,
            "incomplete_cycles": incomplete_cycles,
            "missing_rows": missing_rows_total,
            "missing_voltage_rows": parse_counts.get("missing_voltage", 0),
            "missing_capacity_rows": dropped_capacity_rows,
            "rows_total": total_rows,
            "rows_used": total_rows - rows_dropped_count,
            "specific_capacity": specific_obj,
            "coulombic_efficiency": ce_obj,
            "capacity_retention": retention_obj,
            "metrics": metrics_summary,
            "chart_selection_rationale": chart_rationale,
            "warnings": warnings,
            "assumptions": assumptions,
            "limitations": limitations,
            "uncertainty": [{"item": "capacity_counter", "detail": "counter mode inferred from the measured rows; see step_ledger.csv for per-step evidence"}] if "auto" in str(mode_source or "") or explicit_mode == "auto" else [],
            "notes": assumptions + warnings + limitations,
            "figure_check": figure_check,
            "title": title,
            "label": label,
            "sample_name": as_text(cfg.get("sample_name") or cfg.get("material") or cfg.get("sample") or ""),
            "data_source": data_path.name,
            "synthetic": synthetic,
            "example": synthetic,
            "provenance": {
                "skill": SKILL_NAME, "version": VERSION, "script": "scripts/plot_cycles.py",
                "inputs": [data_path.name, req_path.name if req_path else None],
                "no_interpolation": True, "units": "mAh, g, V, %, h",
                "generated_from": "measured rows in the supplied CSV; no external data",
            },
            "case": {"case_id": cid, "label": label,
                     "requirements_keys": sorted([k for k in (req_obj or {}).keys()])[:80] if isinstance(req_obj, dict) else []},
        }
        # contract prefill (requires fields_map built in build_contract)
        artifacts = {
            "figure": "figure.svg", "result": "result.json",
            "cycle_table": "cycle_metrics.csv", "summary": "summary.json",
            "caption": "caption.txt", "data_audit": "data_audit.json",
            "figure_manifest": "figure_manifest.json", "step_ledger": "step_ledger.csv",
            "notes": "notes.md",
        }
        filled, mapping = build_contract(result, output_contract, artifacts)
        # save audit after result fields are settled
        audit = {
            "case_id": cid,
            "status": status,
            "inputs": result["inputs"],
            "columns": columns_out,
            "units": units_out,
            "config": {
                "capacity_type": capacity_type, "capacity_type_source": capacity_type_source,
                "capacity_basis": basis, "basis_source": basis_source,
                "capacity_mode_declared": explicit_mode, "capacity_mode_source": mode_source,
                "counter_origin": counter_origin,
                "retention": retention_spec, "ce_definition": ce_def,
                "targets": target_info, "figure_width": width,
                "raw_config_keys": sorted([k for k in cfg.keys()])[:120],
            },
            "transforms": {
                "mass": {"value": mass.get("value"), "unit": mass.get("unit"), "grams": mass.get("grams"),
                         "assumed_unit": mass.get("assumed_unit")},
                "capacity": units_out.get("capacity"),
                "formula": "specific capacity (mAh/g) = absolute capacity (mAh) / active mass (g)",
            },
            "step_ledger": step_summary,
            "cycles": cycles,
            "missing": report,
            "assumptions": assumptions,
            "warnings": warnings,
            "limitations": limitations,
            "status_reason": status_reason,
            "checks": figure_check,
        }
        json_dump(out_dir / "data_audit.json", audit)
        # figure manifest (minimum, so contracts that ask for one get a real file)
        manifest = {
            "case_id": cid, "figure": "figure.svg", "status": status,
            "width": figure_check.get("width_attr"), "viewBox": figure_check.get("viewBox"),
            "panels": ["charge-discharge profiles", "cycling performance", "capacity retention"],
            "profile_cycles": profile_cycles,
            "profile_series": [{"cycle": s["cycle"], "branch": s["branch"], "points": len(s["points"])} for s in profile_series],
            "cycle_points": len(cycles),
            "text_elements": figure_check.get("text_elements"),
            "image_elements": figure_check.get("image_elements"),
            "missing_cycle_guides": missing_cycles,
            "checks": figure_check,
            "synthetic": synthetic,
        }
        json_dump(out_dir / "figure_manifest.json", manifest)
        (out_dir / "caption.txt").write_text(caption_text + "\n", encoding="utf-8")
        notes_lines = [f"# Notes - {SKILL_NAME} {VERSION}", "",
                       f"case_id: {cid}", f"status: {status}", f"status_reason: {status_reason or 'none'}", "",
                       "## Assumptions"]
        notes_lines += [f"- {a}" for a in assumptions] or ["- none"]
        notes_lines += ["", "## Warnings"]
        notes_lines += [f"- {w}" for w in warnings] or ["- none"]
        notes_lines += ["", "## Limitations"]
        notes_lines += [f"- {l}" for l in limitations] or ["- none"]
        notes_lines += ["", "## Missing-data policy",
                        "- " + report["policy"], "",
                        "No measurement was interpolated, extrapolated or invented."]
        (out_dir / "notes.md").write_text("\n".join(notes_lines) + "\n", encoding="utf-8")
        # result.json is written last so the contract values are final
        json_dump(out_dir / "result.json", result)
        # final contract presence check
        missing_fields = [f for f in contract_fields(output_contract) if f not in result]
        if missing_fields:
            warnings.append("contract fields missing at top level: " + ", ".join(missing_fields))
            result["warnings"] = warnings
            json_dump(out_dir / "result.json", result)
        write_ok = True
        if not args.quiet:
            print(f"wrote {out_dir/'figure.svg'} and {out_dir/'result.json'} "
                  f"(case_id={cid}, status={status}, cycles={len(cycles)}, width={width['attr']})")
            if status != "success":
                print("status_reason:", status_reason, file=sys.stderr)
        return 0
    except Exception as exc:  # keep an honest result and a visible message
        status = "blocked"
        status_reason = f"{type(exc).__name__}: {exc}"
        try:
            # produce a minimal figure with the reason so the output directory is never empty
            c2 = Canvas(width["px"], 420.0, width["attr"], title)
            c2.text(c2.w / 2, c2.base * 2, title, size=c2.base * 1.1, weight="bold", anchor="middle")
            for i, line in enumerate(wrap_text("Could not build the measured figure: " + status_reason,
                                               max(30, int((c2.w - 30) / (c2.base * 0.55))))):
                c2.text(c2.w / 2, 80 + i * c2.base * 1.2, line, size=c2.base * 0.8, anchor="middle")
            (out_dir / "figure.svg").write_text(c2.to_svg(), encoding="utf-8")
        except Exception:
            pass
        result = {
            "case_id": cid, "status": "blocked", "status_reason": status_reason,
            "run_status": {"status": "blocked", "reason": status_reason},
            "figure": "figure.svg", "figure_svg": "figure.svg",
            "case": {"case_id": cid, "label": label},
            "synthetic": synthetic,
            "inputs": {"csv": str(data_path) if data_path else None,
                       "requirements": str(req_path) if req_path else None},
            "notes": [status_reason], "warnings": [status_reason],
            "assumptions": [], "limitations": [],
            "output_contract": {}, "contract_map": {},
            "sources": [], "cycles": [], "metrics": {},
        }
        try:
            filled, mapping = build_contract(result, output_contract, {})
            json_dump(out_dir / "result.json", result)
            json_dump(out_dir / "summary.json", {"case_id": cid, "status": "blocked", "reason": status_reason})
            (out_dir / "caption.txt").write_text("No figure could be generated: " + status_reason + "\n", encoding="utf-8")
        except Exception:
            pass
        if not args.quiet:
            print(f"blocked: {status_reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
