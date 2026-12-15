"""Render-contract compiler for curve-svg-render-contract (direction B).

meta.json is compiled into an explicit, checkable RENDER CONTRACT: every axis
range, tick, label, series colour and legend entry that the output SVG must
honour. The contract is the single source of truth for the downstream
editability / style-fidelity / round-trip audit gates.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def _rgb(c):
    if c is None:
        return None
    if isinstance(c, (list, tuple)) and len(c) >= 3:
        v = [float(x) for x in c[:3]]
        if max(v) <= 1.0:
            v = [x * 255 for x in v]
        return tuple(int(round(x)) for x in v)
    s = str(c).strip()
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", s)
    if m:
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"#?([0-9a-fA-F]{3})", s)
    if m:
        return tuple(int(ch * 2, 16) for ch in m.group(1))
    m = re.match(r"rgb\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)", s)
    if m:
        return tuple(int(round(float(x))) for x in m.groups())
    names = {"black": (0, 0, 0), "red": (255, 0, 0), "green": (0, 128, 0),
             "blue": (0, 0, 255), "orange": (255, 165, 0), "purple": (128, 0, 128),
             "cyan": (0, 255, 255), "magenta": (255, 0, 255), "yellow": (255, 255, 0),
             "gray": (128, 128, 128), "grey": (128, 128, 128), "brown": (165, 42, 42),
             "navy": (0, 0, 128), "teal": (0, 128, 128), "pink": (255, 192, 203)}
    return names.get(s.lower())


def hexc(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def _num(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    m = re.search(r"-?\d+\.?\d*(?:[eE][-+]?\d+)?", str(x).replace(",", ""))
    return float(m.group(0)) if m else None


def _atype(t):
    s = str(t or "linear").lower()
    if s in ("log", "log10", "logarithmic", "ln"):
        return "log"
    if s in ("fraction", "ratio", "normalized", "normalised", "percent",
             "percentage", "frame_fraction", "height_fraction", "proportion"):
        return "fraction"
    return "linear"


def _kind(k):
    s = str(k or "line").lower()
    return "bar" if s in ("bar", "bars", "column", "columns", "vertical_bar",
                          "histogram", "stick") else "line"


def _axis_obj(d, keys, axes):
    for k in keys:
        if isinstance(d.get(k), dict):
            return d[k]
    for k in keys:
        if isinstance(axes.get(k), dict):
            return axes[k]
    return {}


def _ticks(raw):
    out = []
    if isinstance(raw, dict):
        raw = raw.get("values") or raw.get("ticks") or list(raw.values())
    for it in raw or []:
        if isinstance(it, dict):
            v = _num(it.get("value", it.get("val", it.get("v"))))
            lab = it.get("label", it.get("text"))
            if v is None:
                v = _num(lab)
            out.append({"value": v, "label": str(lab if lab is not None else v),
                        "pixel": _num(it.get("pixel", it.get("pos", it.get("px"))))})
        else:
            v = _num(it)
            out.append({"value": v, "label": str(it), "pixel": None})
    return [t for t in out if t["value"] is not None]


def compile_contract(meta_path):
    data = json.loads(Path(meta_path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("meta.json root is not an object")
    axes = data.get("axes") if isinstance(data.get("axes"), dict) else {}
    xd = _axis_obj(data, ("x_axis", "xaxis", "x", "horizontal"), axes)
    yd = _axis_obj(data, ("y_axis", "yaxis", "y", "vertical"), axes)

    def axis(d):
        ticks = _ticks(d.get("ticks", d.get("tick_values")))
        rng = d.get("range", d.get("lim", d.get("limits")))
        if isinstance(rng, (list, tuple)) and len(rng) >= 2:
            lo, hi = _num(rng[0]), _num(rng[1])
        elif ticks:
            lo, hi = min(t["value"] for t in ticks), max(t["value"] for t in ticks)
        else:
            lo, hi = 0.0, 1.0
        return {"label": str(d.get("name", d.get("label", d.get("title", "")))),
                "type": _atype(d.get("type", d.get("scale"))),
                "lo": lo, "hi": hi, "ticks": ticks}

    raw_series = data.get("series", data.get("curves", data.get("data_series")))
    if isinstance(raw_series, dict):
        raw_series = [dict(v, name=k) if isinstance(v, dict) else {"name": k, "color": v}
                      for k, v in raw_series.items()]
    series = []
    for i, s in enumerate(raw_series or []):
        if not isinstance(s, dict):
            s = {"name": str(s)}
        nm = str(s.get("name", s.get("label", s.get("id", f"series_{i+1}"))))
        col = _rgb(s.get("color", s.get("colour", s.get("rgb", s.get("hex")))))
        series.append({"name": nm, "color": col, "hex": hexc(col) if col else None,
                       "kind": _kind(s.get("type", s.get("kind", s.get("chart_type"))))})

    oc = data.get("output_contract")
    contract_fields = {}
    if isinstance(oc, dict):
        contract_fields = {str(k): v for k, v in oc.items()}
    elif isinstance(oc, list):
        for it in oc:
            if isinstance(it, dict) and "name" in it:
                contract_fields[str(it["name"])] = it.get("path")
            else:
                contract_fields[str(it)] = None

    cid = data.get("case_id", data.get("id", data.get("case")))
    return {"case_id": str(cid) if cid is not None else None,
            "title": str(data.get("title", "")),
            "x": axis(xd), "y": axis(yd), "series": series,
            "output_contract": contract_fields}