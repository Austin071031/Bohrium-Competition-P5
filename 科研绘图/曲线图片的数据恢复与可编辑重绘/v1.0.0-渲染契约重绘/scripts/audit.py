"""Audit gates for direction B: editability, style fidelity, data<->vector round-trip.

These gates are the product. They re-parse the emitted figure.svg and prove:
(E) every label is editable <text> and every datum a real vector primitive,
with no embedded raster; (S) colours/ticks/legend honour the render contract;
(R) inverting the SVG's OWN frame geometry reproduces data.csv. A failure here
forces status=partial — the figure is not delivered as contract-compliant.
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET

NS = "{http://www.w3.org/2000/svg}"


def _norm_rmse(errs, span):
    if not errs:
        return 1.0
    return math.sqrt(sum(e * e for e in errs) / len(errs)) / max(span, 1e-9)


def audit(svg_path, contract, csv_rows):
    txt = svg_path.read_text(encoding="utf-8")
    root = ET.parse(svg_path).getroot()
    gates, metrics = {}, {}

    # ---- E: editability ----
    gates["E_no_raster"] = ("<image" not in txt and "base64" not in txt
                            and "foreignObject" not in txt)
    tick_texts = [e for e in root.iter(NS + "text") if e.get("class") == "tick-label"]
    ntick = len(contract["x"]["ticks"]) + len(contract["y"]["ticks"])
    gates["E_tick_text"] = len(tick_texts) == ntick
    metrics["tick_text_count"] = len(tick_texts)
    ids = {e.get("id") for e in root.iter()}
    gates["E_axis_labels"] = "x-label" in ids and "y-label" in ids
    legend = [e for e in root.iter(NS + "text") if e.get("class") == "legend-label"]
    legend_names = ["".join(e.itertext()) for e in legend]
    gates["E_legend_text"] = len(legend) == len(contract["series"])
    gates["E_title"] = (not contract["title"]) or ("title" in ids)
    series_groups = {e.get("data-series"): e for e in root.iter(NS + "g") if e.get("data-series")}
    vec_ok = True
    for s in contract["series"]:
        g = series_groups.get(s["name"])
        if g is None:
            vec_ok = False
            continue
        nvec = sum(1 for ch in g.iter() if ch.tag in (NS + "polyline", NS + "rect", NS + "path"))
        if nvec < 1:
            vec_ok = False
    gates["E_series_vectors"] = vec_ok

    # ---- S: style fidelity ----
    colors_ok = True
    for s in contract["series"]:
        g = series_groups.get(s["name"])
        if g is None or not s["hex"]:
            continue
        found = set()
        for ch in g.iter():
            for a in ("stroke", "fill"):
                v = ch.get(a)
                if v and v.startswith("#"):
                    found.add(v.lower())
        if s["hex"].lower() not in found:
            colors_ok = False
    gates["S_colors"] = colors_ok
    tick_vals = sorted(float(e.get("data-value")) for e in tick_texts)
    want_vals = sorted([t["value"] for t in contract["x"]["ticks"]] +
                       [t["value"] for t in contract["y"]["ticks"]])
    gates["S_tick_values"] = (len(tick_vals) == len(want_vals) and
                              all(abs(a - b) < 1e-6 * max(1, abs(b)) for a, b in zip(tick_vals, want_vals)))
    gates["S_legend_names"] = legend_names == [s["name"] for s in contract["series"]]

    # ---- R: round-trip through the SVG's own frame geometry ----
    frame = None
    for g in root.iter(NS + "g"):
        if g.get("id") == "plot-frame":
            r = g.find(NS + "rect")
            if r is not None:
                frame = (float(r.get("x")), float(r.get("y")),
                         float(r.get("width")), float(r.get("height")))
    r_ok = frame is not None
    line_rmse, bar_err = {}, {}
    if frame:
        fx, fy, fw, fh = frame
        xt, yt = contract["x"]["type"], contract["y"]["type"]
        xlo, xhi = contract["x"]["lo"], contract["x"]["hi"]
        ylo, yhi = contract["y"]["lo"], contract["y"]["hi"]

        def invx(px):
            if xt == "log":
                zl, zh = math.log10(max(xlo, 1e-12)), math.log10(max(xhi, 1e-12))
                return 10 ** (zl + (px - fx) / fw * (zh - zl))
            return xlo + (px - fx) / fw * (xhi - xlo)

        def invy(py):
            if yt == "log":
                zl, zh = math.log10(max(ylo, 1e-12)), math.log10(max(yhi, 1e-12))
                return 10 ** (zh - (py - fy) / fh * (zh - zl))
            return yhi - (py - fy) / fh * (yhi - ylo)

        csv_by = {}
        for nm, x, y in csv_rows:
            csv_by.setdefault(nm, []).append((x, y))
        for s in contract["series"]:
            nm = s["name"]
            g = series_groups.get(nm)
            truth = csv_by.get(nm, [])
            if g is None or not truth:
                continue
            if s["kind"] == "bar":
                rects = [ch for ch in g.iter(NS + "rect")]
                errs = []
                for r in rects:
                    cx = float(r.get("x")) + float(r.get("width")) / 2
                    cy = float(r.get("y"))
                    xv, yv = invx(cx), invy(cy)
                    j = min(range(len(truth)), key=lambda k: abs(truth[k][0] - xv))
                    errs.append(abs(yv - truth[j][1]))
                span = (math.log10(yhi) - math.log10(ylo)) if yt == "log" else (yhi - ylo)
                bar_err[nm] = _norm_rmse(errs, span)
            else:
                pl = g.find(NS + "polyline")
                if pl is None:
                    r_ok = False
                    continue
                pts = [tuple(map(float, q.split(","))) for q in pl.get("points", "").split()]
                tx = [t[0] for t in truth]
                ty = [t[1] for t in truth]
                errs = []
                for px, py in pts:
                    xv, yv = invx(px), invy(py)
                    if yt == "log":
                        yv, tt = math.log10(max(yv, 1e-12)), [math.log10(max(v, 1e-12)) for v in ty]
                    else:
                        tt = ty
                    if len(tx) >= 2 and tx[0] <= xv <= tx[-1]:
                        pred = float(_interp(xv, tx, tt))
                    else:
                        j = min(range(len(tx)), key=lambda k: abs(tx[k] - xv))
                        pred = tt[j]
                    errs.append(abs(yv - pred))
                span = (math.log10(yhi) - math.log10(ylo)) if yt == "log" else (yhi - ylo)
                line_rmse[nm] = _norm_rmse(errs, span)
        gates["R_lines"] = all(v < 0.02 for v in line_rmse.values()) if line_rmse else True
        gates["R_bars"] = all(v < 0.03 for v in bar_err.values()) if bar_err else True
    else:
        gates["R_lines"] = False
        gates["R_bars"] = False
    metrics["roundtrip_line_nrmse"] = line_rmse
    metrics["roundtrip_bar_nrmse"] = bar_err
    metrics["frame"] = frame

    passed = all(gates.values())
    return {"passed": passed, "gates": gates, "metrics": metrics}


def _interp(x, xs, ys):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x <= xs[i + 1]:
            t = (x - xs[i]) / (xs[i + 1] - xs[i])
            return ys[i] + t * (ys[i + 1] - ys[i])
    return ys[-1]