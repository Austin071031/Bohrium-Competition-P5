# B direction (render-contract): independent implementation module.
# This file is part of the curve-svg-render-contract skill.
"""Series colour separation, legend handling and data extraction (direction A)."""
from __future__ import annotations

import math

import numpy as np

from raster_ops import run_components


def _lum_sat(rgb):
    lum = rgb[..., 0].astype(np.float32) * 0.299 + rgb[..., 1].astype(np.float32) * 0.587 + rgb[..., 2].astype(np.float32) * 0.114
    sat = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2).astype(np.int16)
    return lum, sat


def axis_exclusion(box, shape, ticks):
    H, W = shape
    m = np.zeros((H, W), dtype=bool)
    for side in ("bottom", "top"):
        for r in box.get("spine_rows", {}).get(side, []):
            if 0 <= r < H:
                m[max(0, r - 1):min(H, r + 2), max(0, box["x0"] - 2):min(W, box["x1"] + 3)] = True
    for side in ("left", "right"):
        for c in box.get("spine_cols", {}).get(side, []):
            if 0 <= c < W:
                m[max(0, box["y0"] - 2):min(H, box["y1"] + 3), max(0, c - 1):min(W, c + 2)] = True
    # inward tick marks (short dark lines entering the plot)
    for t in ticks.get("x_in", []):
        p = int(round(t["pos"])); L = int(t["length"])
        m[max(0, box["y1"] - L - 1):box["y1"] + 1, max(0, p - 1):min(W, p + 2)] = True
    for t in ticks.get("y_in", []):
        p = int(round(t["pos"])); L = int(t["length"])
        m[max(0, box["y0"] - 1):min(H, box["y1"] + 1), max(0, box["x0"]):min(W, box["x0"] + L + 2)] = True
    return m


def grid_exclusion(rgb, box, gridlines):
    H, W = rgb.shape[:2]
    m = np.zeros((H, W), dtype=bool)
    lum, sat = _lum_sat(rgb)
    # Only remove light-gray gridline ink.  A mid-gray series (e.g. #7f7f7f)
    # must not be erased where it crosses a gridline.
    grayish = (lum > 170) & (sat < 40)
    for y in gridlines.get("y", []):
        yy = int(round(y))
        band = slice(max(0, yy - 1), min(H, yy + 2))
        m[band, box["x0"]:box["x1"]] |= grayish[band, box["x0"]:box["x1"]]
    for x in gridlines.get("x", []):
        xx = int(round(x))
        band = slice(max(0, xx - 1), min(W, xx + 2))
        m[box["y0"]:box["y1"], band] |= grayish[box["y0"]:box["y1"], band]
    return m


def alpha_for(rgb, color):
    c = np.asarray(color, dtype=np.float32)
    denom = float(np.sum((255.0 - c) ** 2))
    if denom <= 1.0:
        return np.zeros(rgb.shape[:2], dtype=np.float32)
    d = np.sqrt(np.sum((rgb.astype(np.float32) - c[None, None, :]) ** 2, axis=2))
    return np.clip(1.0 - d / math.sqrt(denom), 0.0, 1.2)


def alpha_resid_for(rgb, color):
    """Return blend alpha and distance from the white->colour line.

    alpha alone lets a dark neutral text pixel masquerade as a weak brown or
    blue series pixel.  The residual rejects off-hue pixels (titles, axis
    labels, dark gridlines) while preserving anti-aliased series edges.
    """
    c = np.asarray(color, dtype=np.float32)
    u = 255.0 - c
    denom = float(np.sum(u * u))
    if denom <= 1.0:
        z = np.zeros(rgb.shape[:2], dtype=np.float32)
        return z, z
    v = 255.0 - rgb.astype(np.float32)
    t = np.sum(v * u[None, None, :], axis=2) / denom
    resid = np.sqrt(np.sum((v - t[:, :, None] * u[None, None, :]) ** 2, axis=2))
    d = np.sqrt(np.sum((rgb.astype(np.float32) - c[None, None, :]) ** 2, axis=2))
    alpha = np.clip(1.0 - d / math.sqrt(denom), 0.0, 1.2)
    return alpha.astype(np.float32), resid.astype(np.float32)


def _threshold(color):
    c = np.asarray(color, dtype=np.float32)
    # A pixel is accepted only when it is closer to the series colour than to
    # white by a clear margin.  This rejects light-gray legend frames,
    # gridlines and anti-aliased background while keeping the coloured core.
    if (float(c.max()) - float(c.min())) < 45:
        # black/gray series must not swallow light-gray gridlines or legend frames
        return 0.50
    return 0.35


def assign(rgb, valid, series, exclude=None):
    """Return masks, weights, info for every series with a colour."""
    H, W = rgb.shape[:2]
    alphas = []
    thresholds = []
    for s in series:
        if s.get("color") is None:
            alphas.append(None); thresholds.append(None)
        else:
            a, resid = alpha_resid_for(rgb, s["color"])
            # A pixel is a plausible blend only when it is close to the
            # white->colour line.  Neutral text is rejected for coloured
            # series; black/gray stay grayscale-collinear by construction.
            a = np.where(resid <= 70.0, a, -1.0).astype(np.float32)
            alphas.append(a)
            thresholds.append(_threshold(s["color"]))
    known = [i for i, a in enumerate(alphas) if a is not None]
    masks = {s["name"]: np.zeros((H, W), dtype=bool) for s in series}
    weights = {s["name"]: np.zeros((H, W), dtype=np.float32) for s in series}
    info = {s["name"]: {"color": s.get("color"), "pixels": 0} for s in series}
    if known:
        stack = np.stack([alphas[i] for i in known], axis=0)
        best = np.argmax(stack, axis=0)
        best_val = np.max(stack, axis=0)
        for j, i in enumerate(known):
            s = series[i]
            sel = valid & (best == j) & (best_val >= thresholds[i])
            if exclude is not None:
                sel &= ~exclude
            masks[s["name"]] = sel
            weights[s["name"]] = np.where(sel, np.clip(alphas[i], 0.05, 1.0), 0.0).astype(np.float32)
            info[s["name"]]["pixels"] = int(sel.sum())
    return masks, weights, info


def _dilate(mask, radius=3):
    out = mask.copy()
    for _ in range(radius):
        nxt = out.copy()
        nxt[1:, :] |= out[:-1, :]
        nxt[:-1, :] |= out[1:, :]
        nxt[:, 1:] |= out[:, :-1]
        nxt[:, :-1] |= out[:, 1:]
        out = nxt
    return out


def suppress_dark_edges(rgb, masks, series):
    """Remove anti-aliased edges of a darker gray series from a lighter one.

    A black line's anti-aliased edge can be closer to a gray series colour than
    to black.  Pixels adjacent to the darker series' tight core belong to the
    darker line, not to the gray one.
    """
    grays = []
    for s in series:
        c = s.get("color")
        if c is None:
            continue
        if (max(c) - min(c)) < 45:
            grays.append((sum(c) / 3.0, s))
    grays.sort(key=lambda t: t[0])
    if len(grays) < 2:
        return masks
    rgb_f = rgb.astype(np.float32)
    for idx, (mean_c, lighter) in enumerate(grays):
        if lighter["name"] not in masks:
            continue
        for mean_d, darker in grays[:idx]:
            c = np.asarray(darker["color"], dtype=np.float32)
            d = np.sqrt(np.sum((rgb_f - c[None, None, :]) ** 2, axis=2))
            tol = 25.0 if mean_d < 60 else 15.0
            core = _dilate(d < tol, radius=3)
            masks[lighter["name"]] &= ~core
    return masks


def _dark_text_mask(rgb):
    lum, sat = _lum_sat(rgb)
    return (lum < 135) & (sat < 55)


def detect_legend(rgb, box, series, raw_masks):
    """Find an in-plot legend from small swatch components and remove its box."""
    H, W = rgb.shape[:2]
    x0, x1, y0, y1 = box["x0"], box["x1"], box["y0"], box["y1"]
    pw, ph = max(1, x1 - x0), max(1, y1 - y0)
    dark = _dark_text_mask(rgb)
    def text_like_count(xa, ya, xb, yb):
        if xb <= xa or yb <= ya:
            return 0
        sub = dark[ya:yb, xa:xb]
        comps = run_components(sub)
        n = 0
        for cc in comps:
            if cc["h"] >= 5 and cc["w"] <= 45 and cc["area"] >= 5:
                n += 1
        return n

    candidates = []
    for s in series:
        mask = raw_masks.get(s["name"])
        if mask is None:
            continue
        # limit to the plot interior
        m = np.zeros_like(mask)
        m[y0 + 1:y1, x0 + 1:x1] = mask[y0 + 1:y1, x0 + 1:x1]
        comps = run_components(m)
        for c in comps:
            w, h = c["w"], c["h"]
            if s.get("kind") == "bar":
                ok = (5 <= w <= 80) and (4 <= h <= 40) and (c["y1"] < y1 - 3) and (c["area"] >= 20)
            else:
                ok = (10 <= w <= 110) and (1 <= h <= 14) and (w >= 1.4 * max(1, h)) and (c["area"] >= 15)
            if not ok:
                continue
            # text evidence to the right of the swatch
            tx0 = min(x1, c["x1"] + 2)
            tx1 = min(x1, c["x1"] + 160)
            ty0 = max(y0, c["y0"] - 3)
            ty1 = min(y1, c["y1"] + 4)
            text_count = int(dark[ty0:ty1, tx0:tx1].sum()) if tx1 > tx0 and ty1 > ty0 else 0
            text_comp = text_like_count(tx0, ty0, tx1, ty1) if tx1 > tx0 and ty1 > ty0 else 0
            # a legend is usually near a corner
            near = min(c["x0"] - x0, x1 - c["x1"]) < 0.35 * pw or min(c["y0"] - y0, y1 - c["y1"]) < 0.35 * ph
            candidates.append({"series": s["name"], "kind": s.get("kind"), "bbox": c,
                               "text": text_count, "text_comp": text_comp, "near": near,
                               "cx": (c["x0"] + c["x1"]) / 2, "cy": (c["y0"] + c["y1"]) / 2})
    if not candidates:
        return None, []

    # choose the best candidate per series by text evidence and border proximity
    best_by_series = {}
    for c in candidates:
        key = c["series"]
        # The marker swatch is normally much larger than the glyphs of its
        # label.  Prefer it once there is any text evidence, so the removed
        # legend box covers the whole swatch rather than only the text.
        score = (c["text"] > 0, c["text_comp"] >= 1, c["near"], c["bbox"]["area"], c["text"])
        if key not in best_by_series or score > best_by_series[key][0]:
            best_by_series[key] = (score, c)
    # A real legend swatch is accompanied by text-like glyphs.  Without that
    # evidence a small, flat piece of a data curve is not a legend.
    chosen = [v[1] for v in best_by_series.values() if v[0][0] and v[0][1]]

    # For a single series require stronger evidence (text + near an edge + small)
    if len(chosen) == 1:
        c = chosen[0]
        if not (c["text"] >= 5 and c["text_comp"] >= 1 and c["near"] and c["bbox"]["w"] < 0.25 * pw):
            return None, candidates

    # Prefer a vertically or horizontally aligned group covering several series.
    group = []
    if len(chosen) >= 2:
        # vertical stack: similar x0, different y
        for base in chosen:
            grp = [base]
            for c in chosen:
                if c is base or c["series"] == base["series"]:
                    continue
                if abs(c["bbox"]["x0"] - base["bbox"]["x0"]) <= 14 and abs(c["cy"] - base["cy"]) <= 60:
                    grp.append(c)
            if len(grp) > len(group):
                group = grp
        # horizontal row: similar y, different x
        if len(group) < 2:
            for base in chosen:
                grp = [base]
                for c in chosen:
                    if c is base or c["series"] == base["series"]:
                        continue
                    if abs(c["cy"] - base["cy"]) <= 10 and abs(c["cx"] - base["cx"]) <= 260:
                        grp.append(c)
                if len(grp) > len(group):
                    group = grp
    if len(group) < 2:
        group = chosen if len(chosen) == 1 else []

    if not group:
        return None, candidates

    gx0 = min(c["bbox"]["x0"] for c in group)
    gx1 = max(c["bbox"]["x1"] for c in group)
    gy0 = min(c["bbox"]["y0"] for c in group)
    gy1 = max(c["bbox"]["y1"] for c in group)
    # text is normally to the right of the swatches; cap the removed area
    text_right = min(x1, gx1 + max(90, int(0.28 * pw)))
    region = {"x0": max(x0, gx0 - 10), "x1": text_right,
              "y0": max(y0, gy0 - 15), "y1": min(y1, gy1 + 15),
              "series": sorted({c["series"] for c in group}),
              "candidates": len(candidates), "chosen": len(group)}
    # do not remove a region holding a large fraction of a series' pixels
    for s in series:
        mask = raw_masks.get(s["name"])
        if mask is None:
            continue
        total = int(mask.sum())
        if total == 0:
            continue
        inside = int(mask[region["y0"]:region["y1"], region["x0"]:region["x1"]].sum())
        if inside > 0.85 * total and total > 30:
            return None, candidates
    return region, candidates


def region_mask(box, region):
    H, W = box["H"], box["W"]
    m = np.zeros((H, W), dtype=bool)
    if region:
        m[max(0, region["y0"]):min(H, region["y1"]), max(0, region["x0"]):min(W, region["x1"])] = True
    return m


def _cluster_1d(vals, gap=2):
    if len(vals) == 0:
        return []
    groups = [[int(vals[0])]]
    for v in vals[1:]:
        if int(v) - groups[-1][-1] <= gap:
            groups[-1].append(int(v))
        else:
            groups.append([int(v)])
    return groups


def extract_line(mask, weights, box, xcal, ycal, max_points=1200):
    x0, x1, y0, y1 = box["x0"], box["x1"], box["y0"], box["y1"]
    pts = []
    prev = None
    columns_with = 0
    for x in range(x0 + 1, x1):
        col = mask[y0 + 1:y1, x]
        if not col.any():
            continue
        columns_with += 1
        ys = np.where(col)[0] + y0 + 1
        groups = _cluster_1d(ys, gap=2)
        best = None
        for g in groups:
            g = np.array(g, dtype=int)
            w = weights[g, x].astype(float)
            if w.sum() <= 0:
                w = np.ones(len(g))
            cy = float(np.average(g, weights=w))
            if best is None:
                best = (cy, len(g))
            else:
                if prev is not None:
                    if abs(cy - prev) < abs(best[0] - prev):
                        best = (cy, len(g))
                elif len(g) > best[1]:
                    best = (cy, len(g))
        if best is None:
            continue
        cy = best[0]
        xv, yv = xcal.px2val(x + 0.5), ycal.px2val(cy)
        if xv is None or yv is None:
            continue
        pts.append({"x": xv, "y": yv, "px": x + 0.5, "py": cy})
        prev = cy
    if not pts:
        return [], {"columns_with": 0, "span_columns": 0, "raw_coverage": 0.0}
    # fill small/medium gaps between the first and last observed columns
    filled = []
    for i, p in enumerate(pts):
        if i == 0:
            filled.append(p)
            continue
        q = pts[i - 1]
        if p["px"] - q["px"] > 1.5:
            steps = int(math.floor(p["px"] - q["px"]))
            for k in range(1, steps):
                t = k / steps
                px = q["px"] + (p["px"] - q["px"]) * t
                py = q["py"] + (p["py"] - q["py"]) * t
                xv, yv = xcal.px2val(px), ycal.px2val(py)
                if xv is not None and yv is not None:
                    filled.append({"x": xv, "y": yv, "px": px, "py": py, "interpolated": True})
        filled.append(p)
    # optional thinning for very wide plots
    if len(filled) > max_points:
        idx = np.linspace(0, len(filled) - 1, max_points).round().astype(int)
        filled = [filled[i] for i in sorted(set(idx.tolist()))]
    span = max(1, int(pts[-1]["px"] - pts[0]["px"]))
    return filled, {"columns_with": columns_with, "span_columns": span,
                    "raw_coverage": columns_with / span}


def extract_bars(mask, weights, box, xcal, ycal):
    x0, x1, y0, y1 = box["x0"], box["x1"], box["y0"], box["y1"]
    # columns with a vertical coloured run; group adjacent columns
    cols = []
    for x in range(x0 + 1, x1):
        col = mask[y0 + 1:y1, x]
        if col.any():
            ys = np.where(col)[0] + y0 + 1
            if ys.max() - ys.min() >= 2:
                cols.append(x)
    groups = _cluster_1d(cols, gap=1)
    bars = []
    for g in groups:
        if len(g) < 1:
            continue
        tops, bottoms, weights_sum = [], [], []
        for x in g:
            ys = np.where(mask[y0 + 1:y1, x])[0] + y0 + 1
            if len(ys) == 0:
                continue
            tops.append(int(ys.min()))
            bottoms.append(int(ys.max()))
            weights_sum.append(int(len(ys)))
        if not tops:
            continue
        top = float(np.median(tops))
        bottom = float(np.median(bottoms))
        cx = float(np.average(g, weights=weights_sum))
        xv, yv = xcal.px2val(cx + 0.5), ycal.px2val(top)
        bv = ycal.px2val(bottom)
        if xv is None or yv is None:
            continue
        bars.append({"x": xv, "y": yv, "px": cx + 0.5, "py": top,
                     "width_px": len(g), "base_value": bv, "base_px": bottom})
    return bars, {"columns_with": len(cols), "n_bars": len(bars)}


def extract(series, masks, weights, box, xcal, ycal):
    out = {}
    for s in series:
        nm = s["name"]
        mask = masks.get(nm)
        if mask is None:
            out[nm] = {"kind": s.get("kind", "line"), "points": [], "bars": [],
                       "stats": {"missing": True}}
            continue
        if s.get("kind") == "bar":
            bars, stats = extract_bars(mask, weights[nm], box, xcal, ycal)
            out[nm] = {"kind": "bar", "points": [], "bars": bars, "stats": stats}
        else:
            pts, stats = extract_line(mask, weights[nm], box, xcal, ycal)
            out[nm] = {"kind": "line", "points": pts, "bars": [], "stats": stats}
    return out


def infer_missing_colors(rgb, valid, series):
    """Infer colours only for series whose colour is absent from meta.json.

    This is a fallback; the contest contract normally supplies every colour.
    """
    missing = [i for i, s in enumerate(series) if s.get("color") is None]
    if not missing:
        return series
    lum, sat = _lum_sat(rgb)
    cand = valid & ((sat > 35) | (lum < 120))
    known = [s.get("color") for s in series if s.get("color") is not None]
    if known:
        for c in known:
            c = np.asarray(c, dtype=np.float32)
            d = np.sqrt(np.sum((rgb.astype(np.float32) - c[None, None, :]) ** 2, axis=2))
            cand &= d > 55
    pts = rgb[cand]
    k = len(missing)
    defaults = [(31, 119, 180), (255, 127, 14), (44, 160, 44), (214, 39, 40),
                (148, 103, 189), (140, 86, 75), (227, 119, 194), (127, 127, 127),
                (188, 189, 34), (23, 190, 207)]
    if len(pts) < max(8, k * 6):
        for j, i in enumerate(missing):
            series[i]["color"] = defaults[(j + len(known)) % len(defaults)]
        return series
    pts = pts.astype(np.float32)
    rng = np.random.default_rng(0)
    centers = pts[rng.choice(len(pts), k, replace=False)].copy()
    for _ in range(12):
        d = np.sqrt(np.sum((pts[:, None, :] - centers[None, :, :]) ** 2, axis=2))
        lab = d.argmin(axis=1)
        for j in range(k):
            if (lab == j).any():
                centers[j] = pts[lab == j].mean(axis=0)
    for j, i in enumerate(missing):
        series[i]["color"] = tuple(int(round(x)) for x in centers[j])
    return series
