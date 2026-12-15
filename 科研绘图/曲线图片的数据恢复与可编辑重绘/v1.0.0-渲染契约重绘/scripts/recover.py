"""Data recovery for direction B (solid, deliberately simpler than A).

Direction B spends its engineering budget on the render contract and the
editability/round-trip audit, not on an uncertainty budget. Extraction here is
a straightforward colour-nearest column scan (lines) and baseline-anchored
column runs (bars), mapped through the box-edge calibration.
"""
from __future__ import annotations

import numpy as np


def _region(box, pad=3):
    H, W = box["H"], box["W"]
    l = (box["left"] or int(W * 0.08)) + pad
    r = (box["right"] or int(W * 0.95)) - pad
    t = (box["top"] or int(H * 0.06)) + pad
    b = (box["bottom"] or int(H * 0.92)) + 1
    return max(0, l), min(W, r), max(0, t), min(H, b)


def series_masks(rgb, box, series):
    H, W, _ = rgb.shape
    lum = rgb.astype(float) @ np.array([0.299, 0.587, 0.114])
    spread = rgb.max(2).astype(int) - rgb.min(2).astype(int)
    l, r, t, b = _region(box)
    reg = np.zeros((H, W), bool)
    reg[t:b, l:r] = True
    axislike = (lum < 150) & (spread < 45)
    colored = (spread >= 28) & (lum < 246) & reg & ~axislike
    dark = (lum < 120) & (spread < 30) & reg & ~axislike
    masks, info = {}, {}
    declared = [s for s in series if s["color"]]
    if declared:
        cols = np.array([s["color"] for s in declared], float)
        flat = rgb.reshape(-1, 3).astype(float)
        dist = np.linalg.norm(flat[:, None] - cols[None], axis=2)
        near = dist.argmin(1)
        mind = dist.min(1)
        ok = (mind < 115).reshape(H, W)
        grayish = (cols.max(1) - cols.min(1)) < 35
        for i, s in enumerate(declared):
            sel = (near == i).reshape(H, W) & ok & reg
            sel = sel & (colored | dark) if grayish[i] else sel & colored
            masks[s["name"]] = sel
            info[s["name"]] = {"hex": s["hex"], "pixels": int(sel.sum())}
    else:
        pts = rgb[colored] if colored.any() else rgb[dark]
        base = colored if colored.any() else dark
        k = max(1, len(series))
        names = [s["name"] for s in series] or [f"series_{i+1}" for i in range(k)]
        if len(pts) >= k:
            cent = pts[np.random.default_rng(1).choice(len(pts), k, replace=False)].astype(float)
            for _ in range(12):
                lab = np.linalg.norm(pts[:, None].astype(float) - cent[None], axis=2).argmin(1)
                for j in range(k):
                    if (lab == j).any():
                        cent[j] = pts[lab == j].mean(0)
            lab = np.linalg.norm(rgb.reshape(-1, 3).astype(float)[:, None] - cent[None], axis=2).argmin(1).reshape(H, W)
            for j, nm in enumerate(names[:k]):
                sel = (lab == j) & base
                masks[nm] = sel
                info[nm] = {"hex": "#%02x%02x%02x" % tuple(int(x) for x in cent[j]),
                            "pixels": int(sel.sum())}
    return masks, info


def recover(rgb, box, series, xm, ym):
    masks, info = series_masks(rgb, box, series)
    l, r, t, b = _region(box, pad=1)
    bot = box["bottom"] or b
    rows, perseries = [], {}
    for s in series:
        nm = s["name"]
        mask = masks.get(nm)
        if mask is None:
            perseries[nm] = {"kind": s["kind"], "n": 0}
            continue
        if s["kind"] == "bar":
            base = mask[max(t, bot - 3):min(mask.shape[0], bot + 1), l:r].any(0)
            cols = [l + i for i in range(len(base)) if base[i]]
            groups, cur = [], []
            for c in cols:
                if cur and c - cur[-1] > 2:
                    groups.append(cur); cur = []
                cur.append(c)
            if cur:
                groups.append(cur)
            n = 0
            for g in groups:
                if len(g) < 2:
                    continue
                tops = [t + np.where(mask[t:bot + 1, c])[0].min()
                        for c in g if mask[t:bot + 1, c].any()]
                if not tops:
                    continue
                xv = xm.px2val(sum(g) / len(g) + 0.5)
                yv = ym.px2val(float(np.median(tops)))
                if xv is None or yv is None:
                    continue
                rows.append((nm, xv, yv)); n += 1
            perseries[nm] = {"kind": "bar", "n": n, "pixels": info.get(nm, {}).get("pixels", 0)}
        else:
            n = 0
            for x in range(l, r):
                ys = np.where(mask[t:b, x])[0] + t
                if len(ys) == 0:
                    continue
                c = float(ys.mean())
                xv, yv = xm.px2val(x + 0.5), ym.px2val(c)
                if xv is None or yv is None:
                    continue
                rows.append((nm, xv, yv)); n += 1
            perseries[nm] = {"kind": "line", "n": n, "pixels": info.get(nm, {}).get("pixels", 0)}
    return rows, perseries, masks