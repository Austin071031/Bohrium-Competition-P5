"""Series separation + sub-pixel curve/bar extraction with uncertainty.

Direction A treats every recovered number as a measurement: it carries a
pixel-level sigma propagated through the calibration, and gaps are kept as
gaps (never interpolated into fabricated data).
"""
from __future__ import annotations

import math

import numpy as np

from calibrate import gray, axis_mask
from meta import LOG, FRACTION


def _interior(frame, margin=3):
    H, W = frame["H"], frame["W"]
    l = (frame["left"] or int(W * 0.08)) + margin
    r = (frame["right"] or int(W * 0.95)) - margin
    t = (frame["top"] or int(H * 0.06)) + margin
    # include the baseline row so bars sitting on the axis are captured
    b = (frame["bottom"] or int(H * 0.92)) + 1
    return max(0, l), min(W, r), max(0, t), min(H, b)


def assign_series(rgb, frame, series):
    """Return {name: (mask HxW bool, weight HxW float)} plus assignment info."""
    H, W, _ = rgb.shape
    g = gray(rgb)
    sat = rgb.max(axis=2).astype(int) - rgb.min(axis=2).astype(int)
    l, r, t, b = _interior(frame)
    region = np.zeros((H, W), bool)
    region[t:b, l:r] = True
    am = axis_mask(rgb)
    colored = (sat >= 28) & (g < 246) & region & ~am
    dark = (g < 120) & (sat < 30) & region & ~am

    declared = [s for s in series if s["color"] is not None]
    masks, weights, info = {}, {}, {}
    if declared:
        cols = np.array([s["color"] for s in declared], float)
        flat = rgb.reshape(-1, 3).astype(float)
        d = np.linalg.norm(flat[:, None, :] - cols[None, :, :], axis=2)
        nearest = d.argmin(axis=1)
        mind = d.min(axis=1)
        ok = (mind < 115).reshape(H, W)
        # dark pixels only belong to a declared near-gray/black series
        grayish = (cols.max(axis=1) - cols.min(axis=1)) < 35
        for i, s in enumerate(declared):
            sel = (nearest == i).reshape(H, W) & ok & region
            if grayish[i]:
                sel = sel & (colored | dark)
            else:
                sel = sel & colored
            w = np.clip(1.0 - mind.reshape(H, W) / 115.0, 0.05, 1.0)
            masks[s["name"]] = sel
            weights[s["name"]] = np.where(sel, w, 0.0)
            info[s["name"]] = {"color": s["color"], "pixels": int(sel.sum()),
                               "mode": "declared_color"}
    else:
        # cluster colored ink by RGB k-means (k = number of named series)
        k = max(1, len(series))
        pts = rgb[colored]
        if len(pts) == 0:
            pts = rgb[dark]
            base = dark
        else:
            base = colored
        names = [s["name"] for s in series] or [f"series_{i+1}" for i in range(k)]
        if len(pts) >= k:
            rng = np.random.default_rng(0)
            cent = pts[rng.choice(len(pts), k, replace=False)].astype(float)
            for _ in range(12):
                dd = np.linalg.norm(pts[:, None, :].astype(float) - cent[None], axis=2)
                lab = dd.argmin(axis=1)
                for j in range(k):
                    if (lab == j).any():
                        cent[j] = pts[lab == j].mean(axis=0)
            dd = np.linalg.norm(rgb.reshape(-1, 3).astype(float)[:, None] - cent[None], axis=2)
            lab = dd.argmin(axis=1).reshape(H, W)
            for j, nm in enumerate(names[:k]):
                sel = (lab == j) & base
                masks[nm] = sel
                weights[nm] = np.where(sel, 1.0, 0.0)
                info[nm] = {"color": tuple(int(x) for x in cent[j]),
                            "pixels": int(sel.sum()), "mode": "kmeans"}
    return masks, weights, info


def _y_sigma_per_px(ycal, val):
    if ycal.type == FRACTION:
        top, bot = ycal.frame["top"], ycal.frame["bottom"]
        lo, hi = ycal.span
        if top is None or bot is None or bot == top:
            return 0.0
        return abs((hi - lo) / (bot - top))
    if not ycal.fit:
        return 0.0
    a = ycal.fit["a"]
    if ycal.type == LOG:
        return abs(a * math.log(10) * max(val, 1e-12))
    return abs(a)


def trace_line(mask, weight, frame, xcal, ycal, max_points=600):
    l, r, t, b = _interior(frame, margin=1)
    pts = []
    cal_resid = float(np.median(ycal.fit["resid_px"])) if ycal.fit and ycal.fit["resid_px"] else 0.5
    for x in range(l, r):
        ys = np.where(mask[t:b, x])[0] + t
        if len(ys) == 0:
            continue
        w = weight[t:b, x][mask[t:b, x]]
        if w.sum() <= 0:
            w = np.ones(len(ys))
        c = float((ys * w).sum() / w.sum())
        spread = float(math.sqrt(max(0.0, (w * (ys - c) ** 2).sum() / w.sum())))
        xv = xcal.px2val(x + 0.5)
        yv = ycal.px2val(c)
        if xv is None or yv is None:
            continue
        sig_px = math.sqrt(0.25 + spread ** 2 + cal_resid ** 2)
        pts.append({"x": xv, "y": yv, "px": x + 0.5, "py": c,
                    "sigma_px": sig_px,
                    "sigma_y": _y_sigma_per_px(ycal, yv) * sig_px})
    if len(pts) > max_points:
        idx = np.linspace(0, len(pts) - 1, max_points).round().astype(int)
        pts = [pts[i] for i in sorted(set(idx.tolist()))]
    return pts


def detect_bars(mask, weight, frame, xcal, ycal):
    l, r, t, b = _interior(frame, margin=1)
    bot = frame["bottom"] or b
    base = mask[max(t, bot - 3):min(mask.shape[0], bot + 1), l:r].any(axis=0)
    cols = [l + i for i in range(len(base)) if base[i]]
    bars = []
    if not cols:
        return bars
    groups, cur = [], [cols[0]]
    for c in cols[1:]:
        if c - cur[-1] <= 2:
            cur.append(c)
        else:
            groups.append(cur)
            cur = [c]
    groups.append(cur)
    cal_resid = float(np.median(ycal.fit["resid_px"])) if ycal.fit and ycal.fit["resid_px"] else 0.5
    for grp in groups:
        if len(grp) < 2:
            continue
        tops = []
        for c in grp:
            ys = np.where(mask[t:bot, c])[0]
            if len(ys):
                tops.append(t + ys.min())
        if not tops:
            continue
        top = float(np.median(tops))
        xc = sum(grp) / len(grp) + 0.5
        xv, yv = xcal.px2val(xc), ycal.px2val(top)
        if xv is None or yv is None:
            continue
        sig_px = math.sqrt(0.25 + cal_resid ** 2)
        bars.append({"x": xv, "y": yv, "px": xc, "py": top,
                     "width_px": len(grp), "sigma_px": sig_px,
                     "sigma_y": _y_sigma_per_px(ycal, yv) * sig_px})
    return bars


def extract_series(rgb, frame, series, masks, weights, xcal, ycal):
    out = {}
    for s in series:
        nm = s["name"]
        if nm not in masks:
            out[nm] = {"kind": s["kind"], "points": [], "bars": []}
            continue
        kind = s["kind"]
        if kind == "bar":
            bars = detect_bars(masks[nm], weights[nm], frame, xcal, ycal)
            out[nm] = {"kind": "bar", "points": [], "bars": bars}
        else:
            pts = trace_line(masks[nm], weights[nm], frame, xcal, ycal)
            out[nm] = {"kind": "line", "points": pts, "bars": []}
    return out