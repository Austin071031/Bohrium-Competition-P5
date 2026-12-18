"""Independent render-contract audit for direction B.

The audit re-parses the emitted SVG (it never looks at the extraction masks)
and checks three things:

* E — editability: no raster/base64/foreignObject, real text, vector series;
* S — style: tick values/labels, axis labels, legend entries, series colours,
  present spines, grid and title agree with render_contract.json;
* R — round-trip: SVG geometry is mapped back through the contract's plot area
  and axis ranges and compared with data.csv.

It returns a JSON-serialisable report with a final ``verdict``.
"""
from __future__ import annotations

import csv
import math
import xml.etree.ElementTree as ET


def _local(tag):
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def _text(el):
    return "".join(el.itertext()).strip()


def _num(s):
    try:
        return float(s)
    except Exception:
        return None


def _tick_list(group):
    out = []
    if group is None:
        return out
    for el in group.iter():
        if _local(el.tag) == "text" and "tick-label" in (el.get("class") or ""):
            out.append({"value": _num(el.get("data-value")), "label": _text(el)})
    return out


def _values_match(got, want, rtol=2e-5):
    if len(got) != len(want):
        return False
    for a, b in zip(got, want):
        if a is None or b is None:
            return False
        if abs(a - b) > rtol * max(1.0, abs(a), abs(b)):
            return False
    return True


def _map_x(px, area, axis):
    x0, x1 = area["x0"], area["x1"]
    lo, hi = axis["range"]
    t = (px - x0) / max(1e-12, x1 - x0)
    if axis.get("type") == "log":
        if lo <= 0 or hi <= 0:
            return None
        return 10 ** (math.log10(lo) + t * (math.log10(hi) - math.log10(lo)))
    return lo + t * (hi - lo)


def _map_y(py, area, axis):
    y0, y1 = area["y0"], area["y1"]
    lo, hi = axis["range"]
    t = (y1 - py) / max(1e-12, y1 - y0)
    if axis.get("type") == "log":
        if lo <= 0 or hi <= 0:
            return None
        return 10 ** (math.log10(lo) + t * (math.log10(hi) - math.log10(lo)))
    return lo + t * (hi - lo)


def _norm_delta(a, b, axis):
    lo, hi = axis["range"]
    if axis.get("type") == "log":
        if a is None or b is None or a <= 0 or b <= 0 or lo <= 0 or hi <= 0:
            return None
        span = math.log10(hi) - math.log10(lo)
        return (math.log10(a) - math.log10(b)) / max(1e-12, span)
    span = hi - lo
    return (a - b) / max(1e-12, span)


def _parse_points(points_attr):
    pts = []
    if not points_attr:
        return pts
    for token in points_attr.replace("\n", " ").split():
        if "," in token:
            a, b = token.split(",", 1)
        else:
            parts = token.split()
            if len(parts) < 2:
                continue
            a, b = parts[0], parts[1]
        x, y = _num(a), _num(b)
        if x is not None and y is not None:
            pts.append((x, y))
    return pts


def _load_csv(path):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.reader(f))
    out = {}
    for r in rows[1:]:
        if len(r) < 3:
            continue
        try:
            out.setdefault(r[0], []).append((float(r[1]), float(r[2])))
        except Exception:
            continue
    return out


def audit_svg(svg_path, csv_path, contract):
    issues = []
    try:
        raw = open(svg_path, encoding="utf-8").read()
        root = ET.parse(svg_path).getroot()
    except Exception as e:
        return {"schema": "curve-svg-audit/v1", "verdict": "fail",
                "issues": ["cannot parse SVG: " + repr(e)]}

    text_nodes = [e for e in root.iter() if _local(e.tag) == "text"]
    groups = {e.get("id"): e for e in root.iter()
              if _local(e.tag) == "g" and e.get("id")}
    series_groups = {e.get("data-series"): e for e in root.iter()
                     if _local(e.tag) == "g" and e.get("data-series") is not None}

    low = raw.lower()
    raster_free = ("<image" not in low and "base64" not in low and "foreignobject" not in low)
    if not raster_free:
        issues.append("raster/base64/foreignObject present")

    x_ticks = _tick_list(groups.get("x-ticks"))
    y_ticks = _tick_list(groups.get("y-ticks"))
    expected_x = contract["x_axis"]["ticks"]
    expected_y = contract["y_axis"]["ticks"]
    tick_values_match = (
        _values_match([t["value"] for t in x_ticks], [t["value"] for t in expected_x])
        and _values_match([t["value"] for t in y_ticks], [t["value"] for t in expected_y])
    )
    tick_labels_match = (
        [t["label"] for t in x_ticks] == [t["label"] for t in expected_x]
        and [t["label"] for t in y_ticks] == [t["label"] for t in expected_y]
    )
    if not tick_values_match:
        issues.append("tick values do not match the render contract")
    if not tick_labels_match:
        issues.append("tick labels do not match the render contract")

    id_text = {e.get("id"): _text(e) for e in text_nodes if e.get("id")}
    axis_labels_match = (
        id_text.get("x-label") == contract["x_axis"]["label"]
        and id_text.get("y-label") == contract["y_axis"]["label"]
    )
    if not axis_labels_match:
        issues.append("axis label text does not match the render contract")

    legend_texts = [_text(e) for e in text_nodes
                    if "legend-label" in (e.get("class") or "")]
    legend_entries_match = legend_texts == list(contract.get("legend", {}).get("entries", []))
    if not legend_entries_match:
        issues.append("legend entries do not match the render contract")

    color_issues = []
    vector_ok = 0
    for s in contract.get("series", []):
        g = series_groups.get(s["name"])
        if g is None:
            color_issues.append("missing series group " + s["name"])
            continue
        if any(_local(ch.tag) in ("polyline", "path", "rect", "line") for ch in g.iter()):
            vector_ok += 1
        else:
            color_issues.append("no vector primitive for " + s["name"])
        cols = {str(ch.get(a)).lower() for ch in g.iter() for a in ("stroke", "fill")
                if ch.get(a) and str(ch.get(a)).startswith("#")}
        if s.get("color", "").lower() not in cols:
            color_issues.append("colour missing for " + s["name"])
    series_colors_match = not color_issues
    issues.extend(color_issues)

    frame = groups.get("plot-frame")
    frame_lines = 0 if frame is None else sum(1 for ch in frame.iter() if _local(ch.tag) == "line")
    want_lines = 2 + int(bool(contract.get("spines", {}).get("top"))) + int(bool(contract.get("spines", {}).get("right")))
    spines_match = frame_lines == want_lines
    if not spines_match:
        issues.append("plot frame line count does not match spines in the contract")

    grid_group = groups.get("grid") is not None
    grid_want = bool(contract.get("grid", {}).get("x") or contract.get("grid", {}).get("y"))
    grid_present = grid_group == grid_want
    if not grid_present:
        issues.append("grid presence does not match the render contract")

    title_want = contract.get("title") or ""
    title_got = id_text.get("title", "")
    title_match = (title_got == title_want) if title_want else (title_got == "")
    if not title_match:
        issues.append("title text does not match the render contract")

    legend_rendered = groups.get("legend") is not None
    legend_ok = legend_rendered == bool(contract.get("legend", {}).get("rendered"))
    if not legend_ok:
        issues.append("legend group presence does not match the render contract")

    editability = {
        "raster_free": raster_free,
        "base64_free": "base64" not in low,
        "foreign_object_free": "foreignobject" not in low,
        "text_nodes": len(text_nodes),
        "tick_text_nodes": len(x_ticks) + len(y_ticks),
        "tick_text_expected": len(expected_x) + len(expected_y),
        "axis_label_text": axis_labels_match,
        "legend_text_nodes": len(legend_texts),
        "series_groups": len(series_groups),
        "expected_series": len(contract.get("series", [])),
        "vector_series": vector_ok,
        "all_series_vectors": vector_ok == len(contract.get("series", []))
                              and len(series_groups) == len(contract.get("series", [])),
    }

    style = {
        "tick_values_match": tick_values_match,
        "tick_labels_match": tick_labels_match,
        "axis_labels_match": axis_labels_match,
        "legend_entries_match": legend_entries_match,
        "series_colors_match": series_colors_match,
        "spines_match": spines_match,
        "grid_present": grid_present,
        "title_match": title_match,
        "legend_group_match": legend_ok,
    }

    # R — round-trip geometry -> data and compare with the CSV.
    rows = _load_csv(csv_path)
    area = contract.get("plot_area", {})
    xa, ya = contract.get("x_axis", {}), contract.get("y_axis", {})
    per = []
    rt_ok = True
    for s in contract.get("series", []):
        nm = s["name"]
        g = series_groups.get(nm)
        csv_pts = rows.get(nm, [])
        svg_pts = []
        kind = s.get("kind", "line")
        if g is not None and kind == "bar":
            for ch in g.iter():
                if _local(ch.tag) == "rect" and "bar" in (ch.get("class") or ""):
                    x, y = _num(ch.get("x")), _num(ch.get("y"))
                    w = _num(ch.get("width")) or 0.0
                    if x is not None and y is not None:
                        svg_pts.append((x + w / 2.0, y))
        elif g is not None:
            for ch in g.iter():
                if _local(ch.tag) == "polyline" and "curve" in (ch.get("class") or ""):
                    svg_pts.extend(_parse_points(ch.get("points")))
        if len(svg_pts) != len(csv_pts):
            issues.append(f"roundtrip point count differs for {nm}: svg={len(svg_pts)} csv={len(csv_pts)}")
            rt_ok = False
            per.append({"name": nm, "kind": kind, "n_svg": len(svg_pts),
                        "n_csv": len(csv_pts), "nrmse": None, "pass": False})
            continue
        if not svg_pts:
            per.append({"name": nm, "kind": kind, "n_svg": 0, "n_csv": 0,
                        "nrmse": 0.0, "max_abs": 0.0, "pass": True})
            continue
        ex, ey = [], []
        max_abs = 0.0
        for (px, py), (cx, cy) in zip(svg_pts, csv_pts):
            dx = _map_x(px, area, xa)
            dy = _map_y(py, area, ya)
            nx = _norm_delta(dx, cx, xa)
            ny = _norm_delta(dy, cy, ya)
            if nx is None or ny is None:
                issues.append(f"roundtrip mapping failed for {nm}")
                rt_ok = False
                break
            ex.append(nx)
            ey.append(ny)
            max_abs = max(max_abs, abs(dy - cy))
        if len(ex) != len(svg_pts):
            per.append({"name": nm, "kind": kind, "n_svg": len(svg_pts),
                        "n_csv": len(csv_pts), "nrmse": None, "pass": False})
            continue
        nrmse = math.sqrt(sum((a * a + b * b) / 2.0 for a, b in zip(ex, ey)) / len(ex))
        good = nrmse < 0.01
        if not good:
            issues.append(f"roundtrip nrmse too high for {nm}: {nrmse:.5g}")
            rt_ok = False
        per.append({"name": nm, "kind": kind, "n_svg": len(svg_pts),
                    "n_csv": len(csv_pts), "nrmse": float(nrmse),
                    "max_abs": float(max_abs), "pass": bool(good)})

    # All contract series must have a group; all CSV series must be known.
    if set(rows) - {s["name"] for s in contract.get("series", [])}:
        issues.append("CSV contains a series absent from the render contract")
        rt_ok = False

    roundtrip = {
        "per_series": per,
        "max_nrmse": max((p["nrmse"] for p in per if p.get("nrmse") is not None), default=None),
        "pass": bool(rt_ok),
    }
    verdict = "pass" if (raster_free and not issues) else "fail"
    return {
        "schema": "curve-svg-audit/v1",
        "verdict": verdict,
        "editability": editability,
        "style": style,
        "roundtrip": roundtrip,
        "issues": issues,
    }
