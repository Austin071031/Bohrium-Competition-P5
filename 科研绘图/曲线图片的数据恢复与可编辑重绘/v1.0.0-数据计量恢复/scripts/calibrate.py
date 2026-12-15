"""Pixel->value calibration: frame + tick detection, robust linear/log/fraction fit.

This is the metrology heart of direction A. Every calibration carries its
evidence (tick pairs, residuals, source, confidence) so downstream numbers
are traceable and honest.
"""
from __future__ import annotations

import math

import numpy as np

from meta import LINEAR, LOG, FRACTION


def gray(rgb):
    return (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2])


def axis_mask(rgb):
    g = gray(rgb)
    sat = rgb.max(axis=2).astype(int) - rgb.min(axis=2).astype(int)
    return (g < 150) & (sat < 45)


def detect_frame(rgb):
    am = axis_mask(rgb)
    H, W = am.shape
    x0, x1 = int(W * 0.06), int(W * 0.94)
    y0, y1 = int(H * 0.06), int(H * 0.94)
    rowcount = am[:, x0:x1].sum(axis=1)
    colcount = am[y0:y1, :].sum(axis=0)
    bottom = int(np.argmax(rowcount[int(H * 0.45):]) + int(H * 0.45))
    if rowcount[bottom] < 0.30 * (x1 - x0):
        bottom = None
    left = int(np.argmax(colcount[:int(W * 0.6)]))
    if colcount[left] < 0.30 * (y1 - y0):
        left = None
    top = None
    if bottom is not None:
        seg = rowcount[:max(1, bottom - 8)]
        t = int(np.argmax(seg))
        if seg[t] >= 0.30 * (x1 - x0):
            top = t
    right = None
    if left is not None:
        seg = colcount[left + 8:]
        r = int(np.argmax(seg)) + left + 8
        if seg.max() >= 0.30 * (y1 - y0):
            right = r
    return {"left": left, "right": right, "top": top, "bottom": bottom,
            "H": H, "W": W}


def _cluster(idxs, gap=2):
    groups = []
    cur = [idxs[0]]
    for v in idxs[1:]:
        if v - cur[-1] <= gap:
            cur.append(v)
        else:
            groups.append(cur)
            cur = [v]
    groups.append(cur)
    return [sum(g) / len(g) for g in groups]


def detect_ticks(rgb, frame, orient):
    am = axis_mask(rgb)
    H, W = am.shape
    tmax = max(3, int(0.022 * (H if orient == "x" else W)))
    centers = []
    if orient == "x" and frame["bottom"] is not None:
        b = frame["bottom"]
        lo, hi = (frame["left"] or 0) + 2, (frame["right"] or W) - 2
        for band in (range(b + 1, min(H, b + tmax + 1)),
                     range(max(0, b - tmax), b)):
            cnt = am[list(band), lo:hi].sum(axis=0)
            idxs = [lo + i for i in range(len(cnt)) if cnt[i] >= 2]
            if len(idxs) >= 2:
                centers = _cluster(idxs)
                break
    elif orient == "y" and frame["left"] is not None:
        l = frame["left"]
        lo, hi = (frame["top"] or 0) + 2, (frame["bottom"] or H) - 2
        for band in (range(max(0, l - tmax), l),
                     range(l + 1, min(W, l + tmax + 1))):
            cnt = am[lo:hi, list(band)].sum(axis=1)
            idxs = [lo + i for i in range(len(cnt)) if cnt[i] >= 2]
            if len(idxs) >= 2:
                centers = _cluster(idxs)
                break
    return centers


def _theil_sen(px, val):
    slopes = []
    n = len(px)
    for i in range(n):
        for j in range(i + 1, n):
            if px[j] != px[i]:
                slopes.append((val[j] - val[i]) / (px[j] - px[i]))
    if not slopes:
        return None, None
    a = float(np.median(slopes))
    b = float(np.median([v - a * p for p, v in zip(px, val)]))
    return a, b


def _fit_pairs(px, val, log):
    yy = np.log10(np.maximum(val, 1e-12)) if log else np.asarray(val, float)
    px = np.asarray(px, float)
    a, b = _theil_sen(px.tolist(), yy.tolist())
    if a is None or a == 0:
        return None
    for _ in range(3):
        pred = a * px + b
        resid = np.abs(yy - pred)
        scale = max(1e-9, float(np.median(resid)) * 3 + 1e-6)
        keep = resid <= max(scale, 0.02 * (yy.max() - yy.min() + 1e-9))
        if keep.sum() >= 2:
            A = np.vstack([px[keep], np.ones(keep.sum())]).T
            sol, *_ = np.linalg.lstsq(A, yy[keep], rcond=None)
            a, b = float(sol[0]), float(sol[1])
    pred = a * px + b
    resid_px = np.abs((yy - pred) / a)
    return {"a": a, "b": b, "resid_px": resid_px.tolist(),
            "inlier_frac": float((resid_px < 2.0).mean())}


class AxisCal:
    def __init__(self, orient, atype, frame, pairs, fit, source, confidence, span=None):
        self.orientation = orient
        self.type = atype
        self.frame = frame
        self.pairs = pairs            # list of (pixel, value)
        self.fit = fit                # dict a,b,resid_px or None
        self.source = source
        self.confidence = confidence
        self.span = span or (0.0, 1.0)

    def px2val(self, px):
        if self.type == FRACTION:
            top = self.frame["top"]
            bot = self.frame["bottom"]
            lo, hi = self.span
            if top is None or bot is None or bot == top:
                return None
            return lo + (bot - px) / (bot - top) * (hi - lo)
        if not self.fit:
            return None
        z = self.fit["a"] * px + self.fit["b"]
        return float(10 ** z) if self.type == LOG else float(z)

    def val2px(self, val):
        if self.type == FRACTION:
            top, bot = self.frame["top"], self.frame["bottom"]
            lo, hi = self.span
            if top is None or bot is None or hi == lo:
                return None
            return bot - (val - lo) / (hi - lo) * (bot - top)
        if not self.fit or self.fit["a"] == 0:
            return None
        z = math.log10(max(val, 1e-12)) if self.type == LOG else val
        return (z - self.fit["b"]) / self.fit["a"]

    def evidence(self):
        return {"orientation": self.orientation, "type": self.type,
                "source": self.source, "confidence": self.confidence,
                "pairs": [[round(p, 2), v] for p, v in self.pairs],
                "fit": self.fit, "span": self.span}


def _frame_edges(frame, orient):
    if orient == "x":
        return frame["left"], frame["right"]
    return frame["bottom"], frame["top"]   # pixel descends as value ascends


def _range_fit(frame, orient, atype, rng):
    """The plot box edges ARE the axis limits: build val=f(px) from frame+range."""
    a0, a1 = _frame_edges(frame, orient)   # a0 = low-value edge, a1 = high-value edge
    if a0 is None or a1 is None or a0 == a1:
        return None
    lo, hi = rng
    if atype == LOG:
        lo, hi = math.log10(max(lo, 1e-12)), math.log10(max(hi, 1e-12))
    # value-space coordinate z = lo + (px-a0)/(a1-a0)*(hi-lo); for y a0=bottom,a1=top
    a = (hi - lo) / (a1 - a0)
    b = lo - a * a0
    return {"a": a, "b": b, "resid_px": [], "inlier_frac": 1.0}


def calibrate_axis(rgb, frame, meta_axis, orient):
    atype = meta_axis["type"]
    values = [v for v in meta_axis["ticks"] if v is not None]
    mpix = meta_axis["tick_pixels"]
    rng = meta_axis["range"]
    span = tuple(rng) if rng else (0.0, 1.0)

    if atype == FRACTION:
        ok = frame["top"] is not None and frame["bottom"] is not None
        return AxisCal(orient, FRACTION, frame, [], None,
                       "frame_height", "high" if ok else "low", span)

    # 1) meta-provided pixel positions are authoritative
    if mpix and len(mpix) == len(values) and all(p is not None for p in mpix):
        pairs = sorted(zip(mpix, values), key=lambda t: (t[0] if orient == "x" else -t[0]))
        fit = _fit_pairs([p for p, _ in pairs], [v for _, v in pairs], atype == LOG)
        return AxisCal(orient, atype, frame, pairs, fit, "meta_pixels",
                       "high" if fit else "low")

    centers = detect_ticks(rgb, frame, orient)

    # 2) primary: plot-box edges == axis limits (fundamental for standard plots)
    if rng and len(rng) == 2 and rng[0] is not None and rng[1] is not None:
        fit = _range_fit(frame, orient, atype, rng)
        if fit:
            cal = AxisCal(orient, atype, frame, [], fit, "frame_range", "high")
            # verify against detected ticks; downgrade if they disagree
            if centers:
                resid = []
                for c in centers:
                    v = cal.px2val(c)
                    if v is None:
                        continue
                    # nearest declared tick value
                    vv = min(values, key=lambda t: abs((math.log10(max(t, 1e-12)) if atype == LOG else t)
                                                       - (math.log10(max(v, 1e-12)) if atype == LOG else v)))
                    exp_px = cal.val2px(vv)
                    if exp_px is not None:
                        resid.append(abs(c - exp_px))
                if resid:
                    med = float(np.median(resid))
                    cal.pairs = [[round(c, 2), None] for c in centers]
                    cal.fit["tick_verify_med_px"] = med
                    if med > 3.0:
                        cal.confidence = "medium"
                        cal.source = "frame_range_tick_mismatch"
            return cal

    # 3) fallback: no range -> fit detected ticks (anchor uniform grid on frame)
    cs = sorted(centers)
    if orient == "y":
        cs = cs[::-1]
    vs = sorted(values)
    pairs = []
    conf = "medium"
    if len(cs) >= 2 and len(vs) >= 2:
        if len(cs) == len(vs):
            pairs = list(zip(cs, vs))
            conf = "high"
        else:
            a0, a1 = _frame_edges(frame, orient)
            if a0 is not None and a1 is not None and len(vs) >= 2:
                # assume ticks span the frame; match each center to nearest grid value
                for c in cs:
                    frac = (c - a0) / (a1 - a0)
                    idx = int(round(frac * (len(vs) - 1)))
                    idx = max(0, min(len(vs) - 1, idx))
                    pairs.append((c, vs[idx]))
            else:
                pairs = list(zip(cs, vs[:len(cs)]))
    if len(pairs) >= 2:
        fit = _fit_pairs([p for p, _ in pairs], [v for _, v in pairs], atype == LOG)
        return AxisCal(orient, atype, frame, pairs, fit, "detected_ticks",
                       conf if fit else "low")
    return AxisCal(orient, atype, frame, [], None, "failed", "none")