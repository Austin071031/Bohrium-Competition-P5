"""Re-projection fidelity: does the recovered data land back on the image?

Direction A's truth check. Recovered (x,y) are mapped back to pixel space
with the same calibration and compared against the observed series pixels.
High coverage + low pixel RMSE means the CSV reflects the picture.
"""
from __future__ import annotations

import math

import numpy as np


def _centroid_near(mask, px, py, win=3):
    H, W = mask.shape
    x = int(round(px))
    if x < 0 or x >= W:
        return None
    y0, y1 = max(0, int(py) - win), min(H, int(py) + win + 1)
    ys = np.where(mask[y0:y1, x])[0] + y0
    if len(ys) == 0:
        return None
    return float(ys.mean())


def line_fidelity(points, mask, xcal, ycal):
    if not points:
        return {"coverage": 0.0, "rmse_px": None, "n": 0}
    res, hit = [], 0
    for p in points:
        px = xcal.val2px(p["x"])
        py = ycal.val2px(p["y"])
        if px is None or py is None:
            continue
        c = _centroid_near(mask, px, py)
        if c is not None:
            hit += 1
            res.append(py - c)
    rmse = float(math.sqrt(sum(r * r for r in res) / len(res))) if res else None
    return {"coverage": hit / len(points), "rmse_px": rmse, "n": len(points)}


def bar_fidelity(bars, mask, xcal, ycal):
    if not bars:
        return {"coverage": 0.0, "rmse_px": None, "n": 0}
    res, hit = [], 0
    for p in bars:
        px = xcal.val2px(p["x"])
        py = ycal.val2px(p["y"])
        if px is None or py is None:
            continue
        c = _centroid_near(mask, px, py, win=4)
        if c is not None:
            hit += 1
            res.append(py - c)
    rmse = float(math.sqrt(sum(r * r for r in res) / len(res))) if res else None
    return {"coverage": hit / len(bars), "rmse_px": rmse, "n": len(bars)}