#!/usr/bin/env python3
"""Expectation compiler: data.json -> canonical expectation ledger.

The contest data.json schema is not fixed across cases, so this module
harvests expectations structurally instead of hard-coding one schema:
it walks the JSON tree, recognises sample-like / card-like / axis-like
nodes by key aliases and value shapes, and records a JSON pointer for
every harvested fact so each later verdict can cite its ground truth.

Only the standard library is used.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

NAME_KEYS = {"name", "sample", "sample_name", "label", "title", "id", "sample_id"}
COLOR_KEYS = {"color", "colour", "line_color", "linecolor", "stroke", "curve_color"}
POINTS_KEYS = {"points", "pattern", "data", "curve", "xy", "profile"}
XY_KEYS = {"x", "y", "two_theta", "2theta", "tth", "intensity", "i", "counts"}
PEAKLIST_KEYS = {"peaks", "peak_list", "reflections", "labels", "peak_labels"}
ANGLE_KEYS = {"two_theta", "2theta", "2θ", "tth", "position", "angle", "x", "pos", "twotheta"}
HKL_KEYS = {"hkl", "miller", "miller_index", "plane", "label", "index"}
INTENSITY_KEYS = {"intensity", "i", "rel_intensity", "relative_intensity", "height", "y", "value"}
CARD_KEYS = {"pdf_number", "pdf", "card", "card_number", "pdf_id", "pdf_card", "jcpds", "icdd", "pdf_no", "number"}
CARDLIST_KEYS = {"standard_cards", "cards", "pdf_cards", "reference_cards", "standards", "pdf", "references"}
SAMPLELIST_KEYS = {"samples", "sample_list", "specimens", "curves", "patterns", "series", "sample"}
AXIS_KEYS = {"axes", "axis", "layout", "figure", "plot", "settings", "config"}
XLABEL_KEYS = {"x_label", "xlabel", "x_title", "xaxis_label", "x_axis_label"}
YLABEL_KEYS = {"y_label", "ylabel", "y_title", "yaxis_label", "y_axis_label"}
TICK_KEYS = {"x_ticks", "xticks", "ticks", "x_tick_values", "tick_values"}
XRANGE_KEYS = {"x_range", "xrange", "x_lim", "xlim", "range", "x_limits"}
CONTRACT_KEYS = {"output_contract", "outputcontract", "contract", "outputs_contract"}
CASEID_KEYS = {"case_id", "caseid", "id", "task_id", "case"}
LABEL_FLAG_KEYS = {"label", "show_label", "labelled", "labeled", "annotate", "show_hkl"}


def ptr(path):
    return "/" + "/".join(str(p).replace("~", "~0").replace("/", "~1") for p in path) if path else ""


def norm_text(s):
    """Normalisation for label comparison: case, whitespace, punctuation."""
    s = str(s).strip().lower()
    s = re.sub(r"[\s\u00a0]+", " ", s)
    return s


def norm_hkl(s):
    s = str(s).strip().lower()
    s = re.sub(r"[()\[\]{}\s]", "", s)
    return s


def norm_color(s):
    s = str(s).strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3})", s)
    if m:
        s = "#" + "".join(c * 2 for c in m.group(1))
    if re.fullmatch(r"#([0-9a-f]{6})", s):
        return s
    m = re.fullmatch(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", s)
    if m:
        return "#%02x%02x%02x" % tuple(int(g) for g in m.groups())
    named = {"red": "#ff0000", "blue": "#0000ff", "green": "#008000", "black": "#000000",
             "orange": "#ffa500", "purple": "#800080", "cyan": "#00ffff", "magenta": "#ff00ff",
             "gray": "#808080", "grey": "#808080", "brown": "#a52a2a", "pink": "#ffc0cb",
             "yellow": "#ffff00", "white": "#ffffff", "navy": "#000080", "teal": "#008080",
             "olive": "#808000", "maroon": "#800000", "lime": "#00ff00"}
    return named.get(s, s)


def as_float(v):
    try:
        f = float(str(v).strip().rstrip("°").replace("−", "-"))
        return f
    except Exception:
        return None


def harvest_points(node, path):
    """Return (points[[x,y]], pointer) from any of the common encodings."""
    if isinstance(node, list) and node and isinstance(node[0], (list, tuple)) and len(node[0]) >= 2:
        pts = [[as_float(a), as_float(b)] for a, b in (p[:2] for p in node)]
        if all(p[0] is not None and p[1] is not None for p in pts):
            return pts, ptr(path)
    if isinstance(node, dict):
        xk = next((k for k in node if k.lower() in {"x", "two_theta", "2theta", "tth", "twotheta", "angle", "position"}), None)
        yk = next((k for k in node if k.lower() in {"y", "intensity", "i", "counts"}), None)
        if xk and yk and isinstance(node[xk], list) and isinstance(node[yk], list):
            n = min(len(node[xk]), len(node[yk]))
            pts = [[as_float(node[xk][i]), as_float(node[yk][i])] for i in range(n)]
            if pts and all(p[0] is not None and p[1] is not None for p in pts):
                return pts, ptr(path)
        for k in POINTS_KEYS:
            if k in node:
                got = harvest_points(node[k], path + [k])
                if got:
                    return got
    return None


def harvest_peaks(node, path):
    """Peak list -> [{two_theta, hkl, intensity, label_required, pointer}]."""
    out = []
    if not isinstance(node, list):
        return out
    for i, pk in enumerate(node):
        if not isinstance(pk, dict):
            f = as_float(pk)
            if f is not None:
                out.append({"two_theta": f, "hkl": None, "intensity": None,
                            "label_required": False, "pointer": ptr(path + [i])})
            continue
        angle = next((as_float(pk[k]) for k in pk if k.lower() in ANGLE_KEYS and as_float(pk[k]) is not None), None)
        if angle is None:
            continue
        hkl = next((str(pk[k]) for k in pk if k.lower() in HKL_KEYS and isinstance(pk[k], (str, int))), None)
        inten = next((as_float(pk[k]) for k in pk if k.lower() in INTENSITY_KEYS and as_float(pk[k]) is not None), None)
        lab = any(bool(pk[k]) for k in pk if k.lower() in LABEL_FLAG_KEYS and k.lower() not in HKL_KEYS)
        out.append({"two_theta": angle, "hkl": hkl, "intensity": inten,
                    "label_required": lab, "pointer": ptr(path + [i])})
    return out


def looks_like_sample(node):
    if not isinstance(node, dict):
        return False
    keys = {k.lower() for k in node}
    has_name = bool(keys & NAME_KEYS)
    has_data = bool(keys & (POINTS_KEYS | XY_KEYS | PEAKLIST_KEYS | COLOR_KEYS))
    return has_name and has_data


def looks_like_card(node):
    if not isinstance(node, dict):
        return False
    keys = {k.lower() for k in node}
    if keys & CARD_KEYS:
        return True
    return ("phase" in keys or "material" in keys) and bool(keys & {"lines", "peaks", "sticks", "reflections"})


def compile_expectations(data, pkg_dir):
    """Walk the JSON tree; return the expectation model with pointers."""
    model = {"case_id": None, "samples": [], "cards": [], "axes": {},
             "output_contract": None, "pointers": {}, "warnings": []}
    if not isinstance(data, dict):
        model["warnings"].append("data.json root is not an object; expectations limited")
        data = {}

    for k in CASEID_KEYS:
        if k in data and isinstance(data[k], (str, int)):
            model["case_id"] = str(data[k])
            model["pointers"]["case_id"] = ptr([k])
            break
    if not model["case_id"]:
        model["case_id"] = Path(pkg_dir).name or "xrd-case"
        model["warnings"].append("no case id in data.json; used package directory name")

    for k in CONTRACT_KEYS:
        if k in data:
            model["output_contract"] = data[k]
            model["pointers"]["output_contract"] = ptr([k])
            break

    seen_samples, seen_cards = set(), set()

    def add_sample(node, path):
        key = id(node)
        if key in seen_samples:
            return
        seen_samples.add(key)
        name = next((str(node[k]) for k in node if k.lower() in NAME_KEYS and isinstance(node[k], (str, int))), None)
        if name is None:
            return
        color = next((norm_color(node[k]) for k in node if k.lower() in COLOR_KEYS and isinstance(node[k], str)), None)
        pts = harvest_points(node, path)
        peaks = []
        for k in node:
            if k.lower() in PEAKLIST_KEYS:
                peaks += harvest_peaks(node[k], path + [k])
        s = {"name": name, "color": color,
             "points": pts[0] if pts else None, "points_pointer": pts[1] if pts else None,
             "peaks": peaks, "pointer": ptr(path), "name_pointer": None}
        for k in node:
            if k.lower() in NAME_KEYS and str(node[k]) == name:
                s["name_pointer"] = ptr(path + [k])
                break
        model["samples"].append(s)

    def add_card(node, path):
        key = id(node)
        if key in seen_cards:
            return
        seen_cards.add(key)
        num = None
        for k in node:
            if k.lower() in CARD_KEYS and isinstance(node[k], (str, int)):
                num = str(node[k])
                break
        if num is None:
            return
        phase = next((str(node[k]) for k in node if k.lower() in {"phase", "material", "name", "compound", "title"} and isinstance(node[k], str)), None)
        lines = []
        for k in node:
            if k.lower() in {"lines", "peaks", "sticks", "reflections", "data"}:
                lines += harvest_peaks(node[k], path + [k])
        model["cards"].append({"pdf_number": num, "phase": phase, "lines": lines,
                               "pointer": ptr(path),
                               "number_pointer": ptr(path + [next(k for k in node if k.lower() in CARD_KEYS and str(node[k]) == num)])})

    def walk(node, path):
        if isinstance(node, dict):
            if looks_like_sample(node):
                add_sample(node, path)
            if looks_like_card(node):
                add_card(node, path)
            lk = {k.lower(): k for k in node}
            for alias in XLABEL_KEYS:
                if alias in lk and isinstance(node[lk[alias]], str):
                    model["axes"].setdefault("x_label", node[lk[alias]])
                    model["pointers"].setdefault("x_label", ptr(path + [lk[alias]]))
            for alias in YLABEL_KEYS:
                if alias in lk and isinstance(node[lk[alias]], str):
                    model["axes"].setdefault("y_label", node[lk[alias]])
                    model["pointers"].setdefault("y_label", ptr(path + [lk[alias]]))
            for alias in TICK_KEYS:
                if alias in lk and isinstance(node[lk[alias]], list):
                    vals = [as_float(v) for v in node[lk[alias]]]
                    if vals and all(v is not None for v in vals):
                        model["axes"].setdefault("x_ticks", vals)
                        model["pointers"].setdefault("x_ticks", ptr(path + [lk[alias]]))
            for alias in XRANGE_KEYS:
                if alias in lk and isinstance(node[lk[alias]], list) and len(node[lk[alias]]) == 2:
                    vals = [as_float(v) for v in node[lk[alias]]]
                    if all(v is not None for v in vals):
                        model["axes"].setdefault("x_range", vals)
                        model["pointers"].setdefault("x_range", ptr(path + [lk[alias]]))
            for k, v in node.items():
                kl = k.lower()
                if kl in SAMPLELIST_KEYS and isinstance(v, list):
                    for i, item in enumerate(v):
                        if isinstance(item, dict) and looks_like_sample(item):
                            add_sample(item, path + [k, i])
                        elif isinstance(item, str):
                            # list of names only: still an expectation of presence
                            model["samples"].append({"name": item, "color": None, "points": None,
                                                     "points_pointer": None, "peaks": [],
                                                     "pointer": ptr(path + [k, i]), "name_pointer": ptr(path + [k, i])})
                if kl in CARDLIST_KEYS and isinstance(v, list):
                    for i, item in enumerate(v):
                        if isinstance(item, dict) and looks_like_card(item):
                            add_card(item, path + [k, i])
                walk(v, path + [k])
        elif isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, path + [i])

    walk(data, [])
    # de-duplicate samples by name keeping the richest record
    by_name = {}
    for s in model["samples"]:
        key = norm_text(s["name"])
        if key not in by_name:
            by_name[key] = s
        else:
            old = by_name[key]
            for f in ("color", "points", "points_pointer"):
                if old.get(f) is None and s.get(f) is not None:
                    old[f] = s[f]
            if not old["peaks"] and s["peaks"]:
                old["peaks"] = s["peaks"]
    model["samples"] = list(by_name.values())
    if not model["samples"]:
        model["warnings"].append("no sample-like records recognised in data.json")
    if not model["cards"]:
        model["warnings"].append("no standard-card records recognised in data.json")
    return model


def load(pkg_dir):
    p = Path(pkg_dir) / "data.json"
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"__parse_error__": str(exc)}
    return data
