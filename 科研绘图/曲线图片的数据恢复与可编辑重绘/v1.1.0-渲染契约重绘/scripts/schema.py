# B direction (render-contract): independent implementation module.
# This file is part of the curve-svg-render-contract skill.
"""Tolerant meta/case normalisation for curve digitization (direction A)."""
from __future__ import annotations

import math
import re

try:
    from PIL import ImageColor
except Exception:  # pragma: no cover
    ImageColor = None

MATPLOTLIB_COLORS = {
    "tab:blue": (31, 119, 180), "tab:orange": (255, 127, 14),
    "tab:green": (44, 160, 44), "tab:red": (214, 39, 40),
    "tab:purple": (148, 103, 189), "tab:brown": (140, 86, 75),
    "tab:pink": (227, 119, 194), "tab:gray": (127, 127, 127),
    "tab:grey": (127, 127, 127), "tab:olive": (188, 189, 34),
    "tab:cyan": (23, 190, 207),
    "c0": (31, 119, 180), "c1": (255, 127, 14), "c2": (44, 160, 44),
    "c3": (214, 39, 40), "c4": (148, 103, 189), "c5": (140, 86, 75),
    "c6": (227, 119, 194), "c7": (127, 127, 127), "c8": (188, 189, 34),
    "c9": (23, 190, 207),
}

SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")


def parse_color(value):
    if value is None:
        return None
    if isinstance(value, dict):
        for k in ("hex", "color", "colour", "rgb", "value"):
            if k in value:
                return parse_color(value[k])
        return None
    if isinstance(value, (list, tuple)):
        vals = []
        for x in value[:3]:
            try:
                vals.append(float(x))
            except Exception:
                return None
        if len(vals) != 3:
            return None
        if max(vals) <= 1.0:
            vals = [v * 255 for v in vals]
        return tuple(int(round(max(0, min(255, v)))) for v in vals)
    if isinstance(value, (int, float)):
        return None
    s = str(value).strip()
    if not s or s.lower() in ("none", "transparent", "null"):
        return None
    low = s.lower().replace(" ", "")
    if low in MATPLOTLIB_COLORS:
        return MATPLOTLIB_COLORS[low]
    if ImageColor is not None:
        try:
            rgb = ImageColor.getrgb(s)
            if len(rgb) >= 3:
                return tuple(int(x) for x in rgb[:3])
        except Exception:
            pass
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", s)
    if m:
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"#?([0-9a-fA-F]{3})", s)
    if m:
        h = m.group(1)
        return tuple(int(ch * 2, 16) for ch in h)
    return None


def _num(x):
    if x is None:
        return None
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace("\u2212", "-").replace(",", "")
    if not s:
        return None
    # 10^n / 10**n / 10^n (with Unicode superscripts)
    m = re.fullmatch(r"10\s*(?:\^|\*\*)?\s*([+-]?\d+(?:\.\d+)?)", s)
    if m:
        try:
            return float(10.0 ** float(m.group(1)))
        except Exception:
            return None
    m = re.fullmatch(r"10([⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+)", s)
    if m:
        try:
            return float(10.0 ** int(m.group(1).translate(SUPERSCRIPT)))
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        pass
    m = re.search(r"-?\d+\.?\d*(?:[eE][-+]?\d+)?", s)
    if m:
        try:
            return float(m.group(0))
        except Exception:
            return None
    return None


def _norm_axis_type(raw, log_flag=False):
    if log_flag:
        return "log"
    if raw is None:
        return "linear"
    s = str(raw).strip().lower()
    if s in ("log", "log10", "logarithmic", "logarithm", "ln", "loge", "log_scale"):
        return "log"
    if "log" in s:
        return "log"
    if any(w in s for w in ("fraction", "ratio", "proportion", "percent", "normal",
                            "relative", "normalized", "normalised", "frame")):
        return "fraction"
    return "linear"


def _dict_lookup(obj, keys, depth=0):
    if depth > 3 or not isinstance(obj, dict):
        return None
    for k in keys:
        if k in obj and isinstance(obj[k], dict):
            return obj[k]
    for nest in ("meta", "axes", "chart", "plot", "figure", "spec", "config"):
        v = obj.get(nest)
        if isinstance(v, dict):
            r = _dict_lookup(v, keys, depth + 1)
            if r is not None:
                return r
    return None


def _find_axis(meta, which):
    keys = (("x_axis", "xAxis", "xaxis", "x", "horizontal", "xaxis_spec", "x_spec") if which == "x"
            else ("y_axis", "yAxis", "yaxis", "y", "vertical", "yaxis_spec", "y_spec"))
    r = _dict_lookup(meta, keys)
    if r is not None:
        return r
    if isinstance(meta, dict):
        axes = meta.get("axes")
        if isinstance(axes, dict):
            r = _dict_lookup(axes, keys)
            if r is not None:
                return r
        if isinstance(axes, list) and len(axes) >= 2:
            idx = 0 if which == "x" else 1
            if isinstance(axes[idx], dict):
                return axes[idx]
    # top-level xlim/ylim/min/max may carry range only
    return {}


def _find_list(meta, keys):
    if not isinstance(meta, dict):
        return None
    for k in keys:
        if k in meta and meta[k] is not None:
            return meta[k]
    for nest in ("meta", "chart", "plot", "figure", "spec", "config"):
        v = meta.get(nest)
        if isinstance(v, dict):
            r = _find_list(v, keys)
            if r is not None:
                return r
    return None


def _parse_ticks(raw):
    ticks = []
    if raw is None:
        return ticks
    if isinstance(raw, dict):
        if any(k in raw for k in ("values", "ticks", "tick_values", "tickValues")):
            return _parse_ticks(raw.get("values") or raw.get("ticks") or raw.get("tick_values") or raw.get("tickValues"))
        # mapping value -> label
        for k, v in raw.items():
            val = _num(k)
            if val is not None:
                ticks.append({"value": val, "label": str(v)})
        return sorted(ticks, key=lambda t: t["value"])
    if not isinstance(raw, (list, tuple)):
        return ticks
    for it in raw:
        if isinstance(it, dict):
            val = None
            for k in ("value", "val", "v", "tick", "x", "y"):
                if k in it:
                    val = _num(it[k])
                    if val is not None:
                        break
            label = None
            for k in ("label", "text", "name", "tick_label", "tickLabel"):
                if k in it and it[k] is not None:
                    label = str(it[k])
                    break
            if val is None and label is not None:
                val = _num(label)
            if val is not None:
                pixel = None
                for pk in ("pixel", "pos", "px", "position"):
                    if pk in it and it[pk] is not None:
                        pixel = _num(it[pk])
                        break
                ticks.append({"value": val,
                              "label": label if label is not None else str(it.get("value", val)),
                              "pixel": pixel})
        else:
            val = _num(it)
            if val is not None:
                ticks.append({"value": val, "label": str(it)})
    return sorted(ticks, key=lambda t: t["value"])


def _parse_axis(raw, which, top_meta):
    raw = raw if isinstance(raw, dict) else {}
    typ = None
    for k in ("type", "scale", "axis_type", "axisType", "mode", "scale_type"):
        if k in raw and raw[k] is not None:
            typ = raw[k]
            break
    log_flag = False
    for k in ("log", "is_log", "isLog", "log_scale", "logScale"):
        if raw.get(k) is True:
            log_flag = True
    atype = _norm_axis_type(typ, log_flag)

    ticks_raw = None
    for k in ("ticks", "tick_values", "tickValues", "tickvals", "values", "tick_labels", "tickLabels"):
        if k in raw and raw[k] is not None:
            ticks_raw = raw[k]
            break
    ticks = _parse_ticks(ticks_raw)

    rng = None
    for k in ("range", "limits", "lim", "bounds", "extent", "min_max", "minmax"):
        if k in raw and raw[k] is not None:
            r = raw[k]
            if isinstance(r, (list, tuple)) and len(r) >= 2:
                lo, hi = _num(r[0]), _num(r[1])
            elif isinstance(r, dict):
                lo = _num(r.get("min", r.get("low", r.get("lo", r.get("start")))))
                hi = _num(r.get("max", r.get("high", r.get("hi", r.get("end")))))
            else:
                lo = hi = None
            if lo is not None and hi is not None and hi > lo:
                rng = (lo, hi)
                break
    if rng is None:
        lo = _num(raw.get("min", raw.get("low", raw.get("start"))))
        hi = _num(raw.get("max", raw.get("high", raw.get("end"))))
        if lo is not None and hi is not None and hi > lo:
            rng = (lo, hi)
    if rng is None and isinstance(top_meta, dict):
        for k in ((which + "lim", which + "_range", which + "Range", which + "_limits")):
            r = top_meta.get(k)
            if isinstance(r, (list, tuple)) and len(r) >= 2:
                lo, hi = _num(r[0]), _num(r[1])
                if lo is not None and hi is not None and hi > lo:
                    rng = (lo, hi)
                    break

    label = ""
    for k in ("name", "label", "title", "axis_label", "axisLabel", "display_name", "displayName"):
        if raw.get(k) is not None and str(raw[k]).strip():
            label = str(raw[k])
            break
    if not label:
        unit = raw.get("unit")
        if isinstance(unit, str) and unit.strip():
            label = unit
    return {"label": label, "type": atype, "ticks": ticks, "range": rng}


def _parse_series(raw, top_meta):
    if raw is None:
        raw = _find_list(top_meta, ("series", "curves", "data_series", "dataSeries", "datasets", "lines", "bars"))
    if isinstance(raw, dict):
        items = []
        for name, spec in raw.items():
            if isinstance(spec, dict):
                d = dict(spec)
                d.setdefault("name", name)
                items.append(d)
            else:
                items.append({"name": name, "color": spec})
        raw = items
    if not isinstance(raw, list):
        raw = []
    palette = None
    if isinstance(top_meta, dict):
        for k in ("colors", "colours", "palette"):
            if isinstance(top_meta.get(k), list):
                palette = top_meta[k]
                break
    out = []
    for i, s in enumerate(raw):
        if not isinstance(s, dict):
            s = {"name": str(s)}
        name = None
        for k in ("name", "label", "series", "id", "key", "title"):
            if s.get(k) is not None and str(s[k]).strip():
                name = str(s[k])
                break
        if not name:
            name = f"series_{i + 1}"
        color = None
        for k in ("color", "colour", "hex", "rgb", "rgba", "line_color", "lineColor",
                  "bar_color", "barColor", "fill", "fill_color", "fillColor"):
            if k in s and s[k] is not None:
                color = parse_color(s[k])
                if color:
                    break
        if color is None and palette and i < len(palette):
            color = parse_color(palette[i])
        kind = "line"
        for k in ("type", "kind", "chart_type", "chartType", "plot_type", "plotType", "mode"):
            if s.get(k) is not None:
                kk = str(s[k]).lower()
                if any(w in kk for w in ("bar", "column", "stick", "hist")):
                    kind = "bar"
                break
        linestyle = None
        for k in ("linestyle", "line_style", "lineStyle", "dash", "dashes", "style"):
            if s.get(k) is not None:
                linestyle = s[k]
                break
        marker = s.get("marker", s.get("markers"))
        out.append({"name": name, "color": color, "kind": kind,
                    "linestyle": linestyle, "marker": marker})
    return out


def normalise(meta):
    meta = meta if isinstance(meta, dict) else {}
    x = _parse_axis(_find_axis(meta, "x"), "x", meta)
    y = _parse_axis(_find_axis(meta, "y"), "y", meta)
    series = _parse_series(None, meta)
    title = ""
    if isinstance(meta.get("title"), str):
        title = meta["title"]
    legend = meta.get("legend") if isinstance(meta.get("legend"), dict) else {}
    return {"x": x, "y": y, "series": series, "title": title, "legend": legend,
            "raw": meta}
