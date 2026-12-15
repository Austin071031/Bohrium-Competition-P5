"""Tolerant meta.json reader for curve-digitize (metrology direction).

Normalises the many shapes a coordinate description can take into one
internal spec. Nothing here invents data: unknown fields stay None and are
reported as uncertainty downstream.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

LINEAR = "linear"
LOG = "log"
FRACTION = "fraction"


def _norm_type(t):
    if t is None:
        return LINEAR
    s = str(t).strip().lower()
    if s in ("log", "log10", "logarithmic", "logarithm", "ln", "loge"):
        return LOG
    if s in ("fraction", "ratio", "frame_fraction", "frame-fraction",
             "normalized", "normalised", "relative", "percent", "percentage",
             "proportion", "height_fraction"):
        return FRACTION
    return LINEAR


def _color_rgb(c):
    """Return (r,g,b) 0..255 or None. Accepts #hex, rgb(), [r,g,b], names."""
    if c is None:
        return None
    if isinstance(c, (list, tuple)) and len(c) >= 3:
        try:
            v = [float(x) for x in c[:3]]
            if max(v) <= 1.0:
                v = [x * 255 for x in v]
            return tuple(int(round(x)) for x in v)
        except Exception:
            return None
    s = str(c).strip()
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", s)
    if m:
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"#?([0-9a-fA-F]{3})", s)
    if m:
        h = m.group(1)
        return tuple(int(ch * 2, 16) for ch in h)
    m = re.match(r"rgb\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)", s)
    if m:
        return tuple(int(round(float(x))) for x in m.groups())
    named = {"black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
             "green": (0, 128, 0), "blue": (0, 0, 255), "orange": (255, 165, 0),
             "purple": (128, 0, 128), "cyan": (0, 255, 255), "magenta": (255, 0, 255),
             "yellow": (255, 255, 0), "gray": (128, 128, 128), "grey": (128, 128, 128),
             "brown": (165, 42, 42), "pink": (255, 192, 203), "navy": (0, 0, 128),
             "teal": (0, 128, 128), "olive": (128, 128, 0), "maroon": (128, 0, 0)}
    return named.get(s.lower())


def _norm_kind(k):
    s = str(k or "line").strip().lower()
    if s in ("bar", "bars", "column", "columns", "vertical_bar", "vertical-bar",
             "histogram", "stick"):
        return "bar"
    return "line"


def _ticks(raw):
    """Return (values:list[float], pixels:list[float|None], labels:list[str]).

    Accepts a plain list of numbers/strings, or a list of objects with
    value/label/text and optional pixel/pos/px/x/y.
    """
    vals, pix, labs = [], [], []
    if raw is None:
        return vals, pix, labs
    if isinstance(raw, dict):
        raw = raw.get("values") or raw.get("ticks") or list(raw.values())
    for item in raw:
        if isinstance(item, dict):
            v = item.get("value", item.get("val", item.get("v")))
            lab = item.get("label", item.get("text", item.get("name")))
            p = item.get("pixel", item.get("pos", item.get("px",
                       item.get("x", item.get("y")))))
            if v is None and lab is not None:
                v = _num(lab)
            vals.append(_num(v))
            pix.append(_num(p))
            labs.append(str(lab if lab is not None else v))
        else:
            vals.append(_num(item))
            pix.append(None)
            labs.append(str(item))
    return vals, pix, labs


def _num(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace(",", "")
    m = re.search(r"-?\d+\.?\d*(?:[eE][-+]?\d+)?", s)
    if not m:
        return None
    try:
        return float(m.group(0))
    except Exception:
        return None


def _axis(d, keys):
    if not isinstance(d, dict):
        return {}
    for k in keys:
        if k in d and isinstance(d[k], dict):
            return d[k]
    return {}


def _series(raw):
    out = []
    if isinstance(raw, dict):
        items = []
        for name, spec in raw.items():
            if isinstance(spec, dict):
                items.append(dict(spec, name=spec.get("name", name)))
            else:
                items.append({"name": name, "color": spec})
        raw = items
    if not isinstance(raw, list):
        return out
    for i, s in enumerate(raw):
        if not isinstance(s, dict):
            s = {"name": str(s)}
        name = s.get("name", s.get("label", s.get("id", f"series_{i + 1}")))
        color = s.get("color", s.get("colour", s.get("rgb", s.get("hex"))))
        kind = s.get("type", s.get("kind", s.get("chart_type", s.get("plot_type"))))
        out.append({"name": str(name), "color": _color_rgb(color),
                    "color_raw": color, "kind": _norm_kind(kind)})
    return out


def load_meta(path):
    """Read meta.json -> normalised spec dict. Raises ValueError if unreadable."""
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("meta.json root is not an object")

    axes = data.get("axes") if isinstance(data.get("axes"), dict) else {}
    xd = _axis(data, ("x_axis", "xaxis", "x", "horizontal")) or _axis(axes, ("x", "x_axis", "horizontal"))
    yd = _axis(data, ("y_axis", "yaxis", "y", "vertical")) or _axis(axes, ("y", "y_axis", "vertical"))

    def ax(d):
        vals, pix, labs = _ticks(d.get("ticks", d.get("tick_values", d.get("tickvals"))))
        rng = d.get("range", d.get("lim", d.get("limits")))
        if isinstance(rng, (list, tuple)) and len(rng) >= 2:
            rng = [_num(rng[0]), _num(rng[1])]
        else:
            rng = None
        return {"label": d.get("name", d.get("label", d.get("title", ""))),
                "type": _norm_type(d.get("type", d.get("scale", d.get("axis_type")))),
                "ticks": vals, "tick_pixels": pix, "tick_labels": labs,
                "range": rng}

    series = _series(data.get("series", data.get("curves", data.get("data_series"))))
    oc = data.get("output_contract")
    contract = {}
    if isinstance(oc, dict):
        contract = {str(k): v for k, v in oc.items()}
    elif isinstance(oc, list):
        for it in oc:
            if isinstance(it, dict) and "name" in it:
                contract[str(it["name"])] = it.get("path")
            else:
                contract[str(it)] = None
    case_id = data.get("case_id", data.get("id", data.get("case")))
    return {"case_id": str(case_id) if case_id is not None else None,
            "title": data.get("title", ""),
            "x": ax(xd), "y": ax(yd), "series": series,
            "output_contract": contract, "raw": data}